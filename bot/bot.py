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
    validate_answers
)

# Configuration: Self-destruct delay in seconds (e.g., 60 seconds)
AUTO_DELETE_DELAY = 60.0

# Simple in-memory session store (per user)
# { user_id: {"step": int, "answers": list, "topic": str, "view": SurrenderView, "message": Message, "cleanup_task": Task} }
active_sessions: Dict[int, Dict] = {}


async def safe_delete_message(message: Optional[discord.Message]):
    """Safely delete a message without raising exceptions if already deleted."""
    if message:
        try:
            await message.delete()
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass


def reset_cleanup_task(user_id: int, message: discord.Message):
    """Cancels any existing self-destruct timer and schedules a new one."""
    session = active_sessions.get(user_id)
    if not session:
        return

    # Cancel existing task if running
    old_task = session.get("cleanup_task")
    if old_task and not old_task.done():
        old_task.cancel()

    async def _cleanup():
        await asyncio.sleep(AUTO_DELETE_DELAY)
        await safe_delete_message(message)
        active_sessions.pop(user_id, None)

    session["cleanup_task"] = asyncio.create_task(_cleanup())


class SurrenderView(discord.ui.View):
    """Interactive View for the 3-question surrender process."""

    def __init__(self, user_id: int, topic: Optional[str] = None, step: int = 1):
        super().__init__(timeout=AUTO_DELETE_DELAY)  # Align view timeout with auto-delete
        self.user_id = user_id
        self.topic = topic
        self.step = step
        self.answers: List[str] = []
        self.completed = False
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
                custom_id=f"surrender_{self.step}_{option['value']}"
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
        # Guard: only original user
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "This session is private to the person who started it.",
                ephemeral=True
            )
            return

        # Record answer
        self.answers.append(value)

        # Progress step
        self.step += 1

        if self.step > get_total_steps():
            self.step = 1

        # Continue to next question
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
        header = f"** . {topic_str} **\n\n"
        q_text = f"**{question['text']}**"
        return header + q_text

    async def on_timeout(self):
        """Cleanup on timeout."""
        # Session cleanup is handled by the self-destruct task
        pass


@app_commands.command(name="sedona", description="Begin the Surrender to God process using the Sedona Method")
@app_commands.describe(topic="Optional: What would you like to surrender? (e.g. anxiety, worry, situation)")
async def surrender(interaction: discord.Interaction, topic: Optional[str] = None):
    user_id = interaction.user.id

    # Delete previous session and message if they exist
    old_session = active_sessions.pop(user_id, None)
    if old_session:
        if "cleanup_task" in old_session:
            old_session["cleanup_task"].cancel()
        if "message" in old_session:
            await safe_delete_message(old_session["message"])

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
        f"** . **{f'  **{topic}**' if topic else ''}\n\n"
        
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
