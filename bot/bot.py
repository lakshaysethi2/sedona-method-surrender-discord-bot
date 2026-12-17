"""
Main Discord bot implementation for Sedona Method Surrender to God helper.
Implements the repeating question flows for /sedona and /forgive.
"""
import asyncio
import logging
import os
from typing import Callable, Optional

import discord
from discord import app_commands
from discord.ext import commands, tasks

from bot.forgive import get_forgive_question
from bot.reminders import (
    DEFAULT_EVERY_MINUTES,
    DEFAULT_GOAL,
    DEFAULT_HOURS,
    format_progress,
    get_progress,
    record_practice,
    send_due_reminders,
    set_reminder,
    stop_reminder,
)
from bot.session import (
    active_sessions,
    cleanup_persisted_sessions_on_start,
    delete_persisted_message,
    forget_message,
    reset_cleanup_task,
    safe_delete_message,
)
from bot.surrender import get_question
from bot.views import ForgiveView, QuestionFlowView, SurrenderView

logger = logging.getLogger(__name__)


async def _start_flow_command(
    interaction: discord.Interaction,
    topic: Optional[str],
    command_name: str,
    starting_text: str,
    view_factory: Callable[..., QuestionFlowView],
    get_question_fn: Callable[[int], Optional[dict]],
) -> None:
    """Shared handler for starting a repeating question-flow command."""
    user_id = interaction.user.id
    logger.info(
        "/%s received user_id=%s interaction_id=%s",
        command_name,
        user_id,
        getattr(interaction, "id", None),
    )
    record_practice(user_id)

    await interaction.response.send_message(starting_text, ephemeral=True, delete_after=5)

    # Delete previous session and message if they exist (shared across /sedona and /forgive).
    old_session = active_sessions.pop(user_id, None)
    old_deleted = False
    if old_session:
        logger.info("Found in-memory old session user_id=%s keys=%s", user_id, list(old_session.keys()))
        if "cleanup_task" in old_session:
            old_session["cleanup_task"].cancel()
        if "message" in old_session:
            old_deleted = await safe_delete_message(
                old_session["message"],
                reason=f"new_{command_name}_in_memory_old",
            )

    if old_deleted:
        forget_message(user_id)
    else:
        await delete_persisted_message(interaction.client, user_id)

    # Start new session
    # The view is the source of truth for the current step and answers.
    session = {
        "topic": topic,
    }
    active_sessions[user_id] = session

    # Create interactive view
    view = view_factory(user_id=user_id, topic=topic, step=1)

    # Store reference to prevent garbage collection (good practice)
    session["view"] = view

    first_q = get_question_fn(1)
    content = view.build_message_text(first_q)

    try:
        message = await interaction.channel.send(content, view=view)
        logger.info(
            "/%s channel message sent user_id=%s channel_id=%s message_id=%s",
            command_name,
            user_id,
            message.channel.id,
            message.id,
        )
    except discord.Forbidden:
        # Some channels allow slash-command responses but do not allow the bot to send
        # normal channel messages. Fall back so the command still works; in-memory
        # self-destruct should work, but cleanup after a full container down/up needs
        # normal bot channel access to delete by channel/message id.
        logger.info(
            "Channel send forbidden; falling back to interaction followup user_id=%s channel_id=%s",
            user_id,
            getattr(interaction.channel, "id", None),
        )
        message = await interaction.followup.send(content, view=view, wait=True)
        logger.info(
            "/%s followup message sent user_id=%s channel_id=%s message_id=%s",
            command_name,
            user_id,
            getattr(message.channel, "id", None),
            message.id,
        )
    session["message"] = message

    # Start the self-destruct timer
    reset_cleanup_task(user_id, message)


@app_commands.command(name="sedona", description="Begin the Surrender to God process using the Sedona Method")
@app_commands.describe(topic="Optional: What would you like to surrender? (e.g. anxiety, worry, situation)")
async def surrender(interaction: discord.Interaction, topic: Optional[str] = None):
    await _start_flow_command(
        interaction=interaction,
        topic=topic,
        command_name="sedona",
        starting_text="Starting Sedona…",
        view_factory=SurrenderView,
        get_question_fn=get_question,
    )


@app_commands.command(name="forgive", description="Begin the forgiveness process in the name of Jesus Christ")
@app_commands.describe(topic="Optional: What would you like to forgive? (e.g. anger, hurt, situation)")
async def forgive(interaction: discord.Interaction, topic: Optional[str] = None):
    await _start_flow_command(
        interaction=interaction,
        topic=topic,
        command_name="forgive",
        starting_text="Starting forgiveness…",
        view_factory=ForgiveView,
        get_question_fn=get_forgive_question,
    )


remindme = app_commands.Group(name="remindme", description="Set and manage practice goals and DM reminders")


@remindme.command(name="set", description="Set a /sedona + /forgive practice goal with DM reminders")
@app_commands.describe(
    goal="Number of /sedona + /forgive practices to complete (default 200)",
    hours="Rolling window in hours for the goal (default 12)",
    every_minutes="Minutes between DM reminders (default 60)",
)
async def remindme_set(
    interaction: discord.Interaction,
    goal: app_commands.Range[int, 1, 10000] = DEFAULT_GOAL,
    hours: app_commands.Range[int, 1, 168] = DEFAULT_HOURS,
    every_minutes: app_commands.Range[int, 1, 1440] = DEFAULT_EVERY_MINUTES,
):
    set_reminder(interaction.user.id, goal, hours, every_minutes)
    progress = get_progress(interaction.user.id)
    await interaction.response.send_message(
        f"Reminder set: {format_progress(progress)} I will DM you every {every_minutes} minutes.",
        ephemeral=True,
    )


@remindme.command(name="status", description="Show your practice goal and progress")
async def remindme_status(interaction: discord.Interaction):
    progress = get_progress(interaction.user.id)
    text = f"Progress: {format_progress(progress)}" if progress else "No reminder set. Use /remindme set to start a goal and DM reminder."
    await interaction.response.send_message(text, ephemeral=True)


@remindme.command(name="stop", description="Stop your practice reminder and delete your goal")
async def remindme_stop(interaction: discord.Interaction):
    stopped = stop_reminder(interaction.user.id)
    await interaction.response.send_message("Reminder stopped." if stopped else "No reminder is set.", ephemeral=True)


class SurrenderBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        # Message content intent is a privileged intent and is not needed for slash commands and interaction views.
        super().__init__(command_prefix="!", intents=intents)
        self._startup_cleanup_done = False
        # tree is auto-created by commands.Bot
        self.tree.add_command(surrender)
        self.tree.add_command(forgive)
        self.tree.add_command(remindme)

    async def setup_hook(self):
        # Register slash commands
        await self.tree.sync()
        if not self.check_reminders.is_running():
            self.check_reminders.start()

    @tasks.loop(seconds=60)
    async def check_reminders(self):
        await send_due_reminders(self)

    async def on_ready(self):
        if not self._startup_cleanup_done:
            self._startup_cleanup_done = True
            logger.info("Scheduling startup cleanup check")
            asyncio.create_task(cleanup_persisted_sessions_on_start(self))
        print(f"✅ {self.user} is online and ready!")
        print(f"   Invite URL: https://discord.com/api/oauth2/authorize?client_id={self.user.id}&permissions=2048&scope=bot%20applications.commands")


def run_bot():
    """Entry point to run the bot."""
    log_level = os.getenv("LOG_LEVEL", "WARNING").upper()
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.getLogger("discord").setLevel(os.getenv("DISCORD_LOG_LEVEL", "WARNING").upper())
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        print("❌ ERROR: DISCORD_TOKEN not found in environment!")
        print("   Please set DISCORD_TOKEN in your .env file.")
        return

    bot = SurrenderBot()
    bot.run(token, log_handler=None)


if __name__ == "__main__":
    run_bot()
