"""
Main Discord bot implementation for Sedona Method Surrender to God helper.
Implements the exact 3-question flow with buttons using discord.py.
TDD-first implementation.
"""
import os
import discord
from discord.ext import commands
from discord import app_commands
from typing import Dict, Optional, List
import asyncio

from bot.surrender import (
    get_question,
    get_total_steps,
)

# Configuration: Self-destruct delay in seconds (e.g., 60 seconds)
AUTO_DELETE_DELAY = 60.0

# Discord can occasionally return a transient HTTP error when deleting a
# message. Retrying makes both the idle self-destruct and "delete previous
# message" behaviour much less flaky.
DELETE_RETRY_DELAYS = (0.0, 1.0, 3.0, 8.0)

# Simple in-memory session store (per user)
# { user_id: {"step": int, "answers": list, "topic": str, "view": SurrenderView, "message": Message, "cleanup_task": Task} }
active_sessions: Dict[int, Dict] = {}


async def safe_delete_message(message: Optional[discord.Message]) -> bool:
    """Delete a Discord message with retries.

    Returns True when the message is gone (including already deleted) and False
    when Discord repeatedly refuses/fails the deletion. This function never
    raises deletion exceptions to callers.
    """
    if message is None:
        return True

    for attempt, delay in enumerate(DELETE_RETRY_DELAYS):
        if delay:
            await asyncio.sleep(delay)

        try:
            await message.delete()
            return True
        except discord.NotFound:
            # Already deleted is success for cleanup purposes.
            return True
        except discord.Forbidden:
            # Missing permissions will not be fixed by retrying.
            return False
        except discord.HTTPException:
            # Discord/network hiccup. Try again unless this was our last try.
            if attempt == len(DELETE_RETRY_DELAYS) - 1:
                return False

    return False


def reset_cleanup_task(user_id: int, message: discord.Message):
    """Cancel any existing self-destruct timer and schedule a new one.

    The cleanup is bound to the *current* session object so an old timer can not
    accidentally remove a newer session if commands/buttons race each other.
    """
    session = active_sessions.get(user_id)
    if not session:
        return

    old_task = session.get("cleanup_task")
    if old_task and not old_task.done():
        old_task.cancel()

    session["message"] = message
    session_ref = session

    async def _cleanup():
        try:
            await asyncio.sleep(AUTO_DELETE_DELAY)
            await safe_delete_message(message)

            view = session_ref.get("view")
            if view:
                view.stop()

            # Only remove the session if it is still the same session this
            # timer was created for. This avoids old timers clobbering new runs.
            if active_sessions.get(user_id) is session_ref:
                active_sessions.pop(user_id, None)
        except asyncio.CancelledError:
            # Normal path when the user clicks a button or starts a new session.
            return

    session["cleanup_task"] = asyncio.create_task(_cleanup())


class SurrenderView(discord.ui.View):
    """Interactive View for the 3-question surrender process."""

    def __init__(self, user_id: int, topic: Optional[str] = None, step: int = 1):
        # Keep the View alive slightly longer than the message cleanup timer so
        # the explicit cleanup task is responsible for deleting the message.
        super().__init__(timeout=AUTO_DELETE_DELAY + max(DELETE_RETRY_DELAYS))
        self.user_id = user_id
        self.topic = topic
        self.step = step
        self.answers: List[str] = []
        self.completed = False
        self._lock = asyncio.Lock()
        self._build_buttons()

    def _build_buttons(self):
        """Clear and rebuild buttons based on current step."""
        self.clear_items()
        question = get_question(self.step)
        if not question:
            return

        for option in question["options"]:
            button = discord.ui.Button(
                label=option["label"],
                style=discord.ButtonStyle.primary if option["value"] != "no" else discord.ButtonStyle.secondary,
                custom_id=f"surrender_{self.user_id}_{self.step}_{option['value']}"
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
        """Handle a button press and progress the flow."""
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "This session is private to the person who started it.",
                ephemeral=True
            )
            return

        async with self._lock:
            if self.completed:
                try:
                    await interaction.response.defer()
                except discord.InteractionResponded:
                    pass
                return

            self.answers.append(value)

            session = active_sessions.get(self.user_id)
            if session:
                session["answers"] = list(self.answers)

            # Final answer: acknowledge the interaction promptly, then delete the
            # message directly instead of relying on the later idle timer.
            if len(self.answers) >= get_total_steps() or self.step >= get_total_steps():
                self.completed = True
                self.stop()

                cleanup_task = session.get("cleanup_task") if session else None
                if cleanup_task and not cleanup_task.done():
                    cleanup_task.cancel()

                try:
                    await interaction.response.defer()
                except discord.InteractionResponded:
                    pass

                await safe_delete_message(interaction.message)

                if active_sessions.get(self.user_id) is session:
                    active_sessions.pop(self.user_id, None)
                return

            # Continue to next question
            self.step += 1
            if session:
                session["step"] = self.step

            self._build_buttons()
            question = get_question(self.step)
            if question:
                content = self._build_question_message(question)
                await interaction.response.edit_message(
                    content=content,
                    view=self
                )
                # Refresh self-destruct timer on activity
                reset_cleanup_task(self.user_id, interaction.message)

    def _build_question_message(self, question: Dict) -> str:
        """Build the message text for current step."""
        topic_str = f"  **{self.topic}**" if self.topic and self.topic.strip() else ""
        header = f"{topic_str}\n\n"
        q_text = f"**{question['text']}**"
        return header + q_text

    async def on_timeout(self):
        """Stop the View; message deletion is handled by cleanup_task."""
        self.stop()


@app_commands.command(name="sedona", description="Begin the Surrender to God process using the Sedona Method")
@app_commands.describe(topic="Optional: What would you like to surrender? (e.g. anxiety, worry, situation)")
async def surrender(interaction: discord.Interaction, topic: Optional[str] = None):
    user_id = interaction.user.id

    # Delete previous session and message if they exist
    old_session = active_sessions.pop(user_id, None)
    if old_session:
        old_task = old_session.get("cleanup_task")
        if old_task and not old_task.done():
            old_task.cancel()

        old_view = old_session.get("view")
        if old_view:
            old_view.stop()

        await safe_delete_message(old_session.get("message"))

    # Start new session
    session = {
        "step": 1,
        "answers": [],
        "topic": topic,
    }
    active_sessions[user_id] = session

    # Create interactive view
    view = SurrenderView(user_id=user_id, topic=topic, step=1)

    # Store reference to prevent garbage collection (good practice)
    session["view"] = view

    first_q = get_question(1)
    content = (
        f"{f'  **{topic}**' if topic else ''}\n\n"
        f"**{first_q['text']}**"
    )

    await interaction.response.send_message(content, view=view, ephemeral=False)

    # Retrieve the sent message to manage deletion
    message = await interaction.original_response()
    session["message"] = message

    # Start the self-destruct timer
    reset_cleanup_task(user_id, message)


class SurrenderBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        # Message content intent is a privileged intent and is not needed for slash commands and interaction views.
        super().__init__(command_prefix="!", intents=intents)
        # tree is auto-created by commands.Bot
        self.tree.add_command(surrender)

    async def setup_hook(self):
        # Register slash commands
        await self.tree.sync()

    async def on_ready(self):
        print(f"✅ {self.user} is online and ready!")
        print(f"   Invite URL: https://discord.com/api/oauth2/authorize?client_id={self.user.id}&permissions=2048&scope=bot%20applications.commands")



def run_bot():
    """Entry point to run the bot."""
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        print("❌ ERROR: DISCORD_TOKEN not found in environment!")
        print("   Please set DISCORD_TOKEN in your .env file.")
        return

    bot = SurrenderBot()
    bot.run(token)


if __name__ == "__main__":
    run_bot()
