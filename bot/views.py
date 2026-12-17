"""
Shared Discord UI views for the question-flow commands (/sedona and /forgive).
"""
import logging
from typing import Callable, Dict, Optional

import discord

from bot.forgive import get_forgive_question, get_forgive_total_steps
from bot.reminders import (
    DEFAULT_EVERY_MINUTES,
    DEFAULT_GOAL,
    DEFAULT_HOURS,
    format_progress,
    get_progress,
    set_reminder,
    stop_reminder,
)
from bot.session import active_sessions, AUTO_DELETE_DELAY, reset_cleanup_task
from bot.surrender import get_question, get_total_steps

logger = logging.getLogger(__name__)


class QuestionFlowView(discord.ui.View):
    """Generic interactive view for an endless looping question flow."""

    flow_id: str = "flow"

    def __init__(
        self,
        user_id: int,
        topic: Optional[str],
        step: int,
        get_question_fn: Callable[[int], Optional[Dict]],
        total_steps_fn: Callable[[], int],
    ):
        super().__init__(timeout=AUTO_DELETE_DELAY)  # Align view timeout with the message auto-delete delay.
        self.user_id = user_id
        self.topic = topic
        self.step = step
        self.get_question_fn = get_question_fn
        self.total_steps_fn = total_steps_fn
        # Each entry is one of the current question's predefined option values
        # (see the guard in handle_button); never free-form user input.
        self.answers: list = []
        self._build_buttons()

    def _build_buttons(self):
        """Clear and rebuild buttons based on current step."""
        self.clear_items()
        question = self.get_question_fn(self.step)
        if not question:
            return

        for option in question["options"]:
            button = discord.ui.Button(
                label=option["label"],
                style=discord.ButtonStyle.secondary if option["value"] in ("no", "later") else discord.ButtonStyle.primary,
                custom_id=f"{self.flow_id}_{self.step}_{option['value']}"
            )
            # Bind the callback dynamically
            button.callback = self._make_button_callback(option["value"])
            self.add_item(button)

    def _make_button_callback(self, value: str):
        """Factory to create bound callbacks."""
        async def callback(interaction: discord.Interaction):
            await self.handle_button(interaction, value)
        return callback

    async def handle_button(self, interaction: discord.Interaction, value: str):
        """Handle a button press and progress the flow.

        `value` is supplied by the button's callback, which is bound to that
        button's predefined option value, so in normal operation it is always
        one of the current question's valid option values. The guard below
        enforces that contract as defense-in-depth (e.g. against stale or
        otherwise unexpected interactions).
        """
        # Guard: only original user
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "This session is private to the person who started it.",
                ephemeral=True
            )
            return

        # Guard: the pressed value must be one of the current question's options.
        question = self.get_question_fn(self.step)
        valid_values = {opt["value"] for opt in question["options"]} if question else set()
        if value not in valid_values:
            logger.warning(
                "Unexpected button value flow=%s user_id=%s step=%s value=%s",
                self.flow_id,
                self.user_id,
                self.step,
                value,
            )
            await interaction.response.send_message(
                "That selection wasn't recognised. Please use the buttons shown.",
                ephemeral=True,
            )
            return

        logger.info(
            "Button pressed flow=%s user_id=%s step=%s value=%s",
            self.flow_id,
            self.user_id,
            self.step,
            value,
        )

        # Record answer
        self.answers.append(value)

        # Progress step
        self.step += 1

        if self.step > self.total_steps_fn():
            # Endless loop: after the last question, return to question 1.
            self.step = 1

        # Continue to next question
        self._build_buttons()

        question = self.get_question_fn(self.step)
        if question:
            content = self.build_message_text(question)
            await interaction.response.edit_message(
                content=content,
                view=self
            )
            # Refresh self-destruct timer on activity. Prefer the originally sent
            # channel message object so delete() uses the bot-owned message path.
            session = active_sessions.get(self.user_id, {})
            reset_cleanup_task(self.user_id, session.get("message", interaction.message))

    def build_message_text(self, question: Dict) -> str:
        """Build the message text for current step."""
        topic_str = f"  **{self.topic}**" if self.topic and self.topic.strip() else ""
        header = f"{topic_str}\n\n"
        q_text = f"**{question['text']}**"
        return header + q_text


class SurrenderView(QuestionFlowView):
    """Interactive View for the 3-question surrender process."""

    flow_id = "surrender"

    def __init__(self, user_id: int, topic: Optional[str] = None, step: int = 1):
        super().__init__(
            user_id=user_id,
            topic=topic,
            step=step,
            get_question_fn=get_question,
            total_steps_fn=get_total_steps,
        )


class ForgiveView(QuestionFlowView):
    """Interactive View for the 3-question forgiveness process."""

    flow_id = "forgive"

    def __init__(self, user_id: int, topic: Optional[str] = None, step: int = 1):
        super().__init__(
            user_id=user_id,
            topic=topic,
            step=step,
            get_question_fn=get_forgive_question,
            total_steps_fn=get_forgive_total_steps,
        )


GOAL_PRESETS = (50, 100, 200, 500)
HOUR_PRESETS = (3, 6, 12, 24)
MINUTE_PRESETS = (15, 30, 60)
BS = discord.ButtonStyle


class ReminderView(discord.ui.View):
    """Button-driven /remindme menu and preset picker."""

    def __init__(self, user_id):
        super().__init__(timeout=300)
        self.user_id = user_id
        self.mode = "menu"
        self.goal = DEFAULT_GOAL
        self.hours = DEFAULT_HOURS
        self.every_minutes = DEFAULT_EVERY_MINUTES
        self.notice = "Practice reminder"
        self._build()

    def _btn(self, label, style, row, callback):
        button = discord.ui.Button(label=label, style=style, row=row)
        button.callback = callback
        return button

    def _style(self, selected):
        return BS.primary if selected else BS.secondary

    def _build(self):
        self.clear_items()
        if self.mode == "menu":
            self.add_item(self._btn("Set", BS.primary, 0, self._show_set))
            self.add_item(self._btn("Status", BS.secondary, 0, self._edit))
            self.add_item(self._btn("Stop", BS.danger, 0, self._stop))
            return
        for value in GOAL_PRESETS:
            self.add_item(self._btn(str(value), self._style(value == self.goal), 0, self._pick("goal", value)))
        for value in HOUR_PRESETS:
            self.add_item(self._btn(f"{value}h", self._style(value == self.hours), 1, self._pick("hours", value)))
        for value in MINUTE_PRESETS:
            self.add_item(self._btn(f"{value}m", self._style(value == self.every_minutes), 2, self._pick("every_minutes", value)))
        self.add_item(self._btn("Save", BS.success, 3, self._save))
        self.add_item(self._btn("Back", BS.secondary, 3, self._back))

    def _pick(self, field, value):
        async def callback(interaction):
            setattr(self, field, value)
            await self._edit(interaction)
        return callback

    def render(self):
        if self.mode == "set":
            return (
                f"Set practice reminder\n\nGoal: {self.goal} /sedona + /forgive\n"
                f"Window: {self.hours}h\nDM every: {self.every_minutes}m\n\nPick presets, then Save."
            )
        progress = get_progress(self.user_id)
        status = format_progress(progress) if progress else "No reminder set."
        return f"{self.notice}\n{status}"

    async def _edit(self, interaction):
        self._build()
        await interaction.response.edit_message(content=self.render(), view=self)

    async def _show_set(self, interaction):
        self.mode = "set"
        await self._edit(interaction)

    async def _stop(self, interaction):
        self.notice = "Reminder stopped." if stop_reminder(self.user_id) else "No reminder was set."
        self.mode = "menu"
        await self._edit(interaction)

    async def _save(self, interaction):
        set_reminder(self.user_id, self.goal, self.hours, self.every_minutes)
        self.notice = f"Reminder saved. I will DM you every {self.every_minutes} minutes."
        self.mode = "menu"
        await self._edit(interaction)

    async def _back(self, interaction):
        self.mode = "menu"
        await self._edit(interaction)
