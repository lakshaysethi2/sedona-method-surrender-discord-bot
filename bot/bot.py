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
    generate_final_message,
    validate_answers
)

# Simple in-memory session store (per user)
# { user_id: {"step": int, "answers": list, "topic": str, "view": SurrenderView } }
active_sessions: Dict[int, Dict] = {}


class SurrenderView(discord.ui.View):
    """Interactive View for the 3-question surrender process."""

    def __init__(self, user_id: int, topic: Optional[str] = None, step: int = 1):
        super().__init__(timeout=300.0)  # 5 min timeout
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
            # Completed!
            self.completed = True
            final_msg = generate_final_message(self.answers, self.topic)

            # Remove all buttons
            self.clear_items()
            self.stop()

            # Clean up session
            if self.user_id in active_sessions:
                del active_sessions[self.user_id]

            await interaction.response.edit_message(
                content=final_msg,
                view=self
            )
            return

        # Continue to next question
        self._build_buttons()

        question = get_question(self.step)
        if question:
            content = self._build_question_message(question)
            await interaction.response.edit_message(
                content=content,
                view=self
            )

    def _build_question_message(self, question: Dict) -> str:
        """Build the message text for current step."""
        step = self.step
        total = get_total_steps()
        topic_str = f" about **{self.topic}**" if self.topic and self.topic.strip() else ""

        header = f"**Surrender to God**{topic_str}\n\n"
        progress = f"Step {step} of {total}\n\n"
        q_text = f"**{question['text']}**"

        return header + progress + q_text

    async def on_timeout(self):
        """Cleanup on timeout."""
        if self.user_id in active_sessions:
            del active_sessions[self.user_id]


class SurrenderBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # optional, not strictly needed
        super().__init__(command_prefix="!", intents=intents)
        # tree is auto-created by commands.Bot

    async def setup_hook(self):
        # Register slash commands
        await self.tree.sync()

    async def on_ready(self):
        print(f"✅ {self.user} is online and ready!")
        print(f"   Invite URL: https://discord.com/api/oauth2/authorize?client_id={self.user.id}&permissions=2048&scope=bot%20applications.commands")

    @app_commands.command(name="surrender", description="Begin the Surrender to God process using the Sedona Method")
    @app_commands.describe(topic="Optional: What would you like to surrender? (e.g. anxiety, worry, situation)")
    async def surrender(self, interaction: discord.Interaction, topic: Optional[str] = None):
        user_id = interaction.user.id

        # If existing session, restart it
        if user_id in active_sessions:
            del active_sessions[user_id]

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
            f"**Surrender to God**{f' about **{topic}**' if topic else ''}\n\n"
            f"Step 1 of 3\n\n"
            f"**{first_q['text']}**"
        )

        await interaction.response.send_message(content, view=view, ephemeral=False)


def run_bot():
    """Entry point to run the bot."""
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        print("❌ ERROR: DISCORD_TOKEN not found in environment!")
        print("   Please set DISCORD_TOKEN in your .env file.")
        return

    bot = SurrenderBot()

    # Add the tree sync on startup if needed
    @bot.event
    async def on_ready():
        await bot.tree.sync()
        print(f"✅ Bot ready: {bot.user}")

    bot.run(token)


if __name__ == "__main__":
    run_bot()
