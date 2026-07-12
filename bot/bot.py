"""
Main Discord bot implementation for Sedona Method Surrender to God helper.
Implements the exact 3-question flow with buttons using discord.py.
TDD-first implementation.
"""
import os
import json
import time
import discord
from discord.ext import commands
from discord import app_commands
from pathlib import Path
from typing import Dict, Optional, List
import asyncio

from bot.surrender import (
    get_question,
    get_total_steps,
    validate_answers
)

# Configuration: Self-destruct delay in seconds (e.g., 60 seconds)
AUTO_DELETE_DELAY = 60.0
STATE_FILE = Path(os.getenv("SEDONA_STATE_FILE", "sessions/sedona_state.json"))
MAX_STATE_BYTES = 100 * 1024

# Simple in-memory session store (per user)
# { user_id: {"step": int, "answers": list, "topic": str, "view": SurrenderView, "message": Message, "message_id": int, "cleanup_task": Task} }
active_sessions: Dict[int, Dict] = {}


def _load_state() -> Dict:
    """Load small persisted message metadata used only for cleanup after restarts."""
    try:
        with STATE_FILE.open("r", encoding="utf-8") as f:
            state = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        state = {}
    if not isinstance(state, dict):
        state = {}
    sessions = state.get("sessions")
    if not isinstance(sessions, dict):
        state["sessions"] = {}
    return state


def _save_state(state: Dict):
    """Persist state, pruning oldest records to stay below 100kb."""
    sessions = state.setdefault("sessions", {})
    while sessions:
        payload = json.dumps(state, separators=(",", ":")).encode("utf-8")
        if len(payload) <= MAX_STATE_BYTES:
            break
        oldest_user_id = min(
            sessions,
            key=lambda uid: sessions[uid].get("updated_at", 0)
        )
        sessions.pop(oldest_user_id, None)

    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp_file = STATE_FILE.with_suffix(".tmp")
    with tmp_file.open("w", encoding="utf-8") as f:
        json.dump(state, f, separators=(",", ":"))
    tmp_file.replace(STATE_FILE)


def remember_message(user_id: int, message: discord.Message):
    """Remember the latest bot message for a user so a restart can still delete it."""
    state = _load_state()
    state["sessions"][str(user_id)] = {
        "channel_id": int(message.channel.id),
        "message_id": int(message.id),
        "updated_at": time.time(),
    }
    _save_state(state)


def forget_message(user_id: int):
    state = _load_state()
    if state["sessions"].pop(str(user_id), None) is not None:
        _save_state(state)


async def safe_delete_message(message: Optional[discord.Message]):
    """Safely delete a message without raising exceptions if already deleted."""
    if message:
        try:
            await message.delete()
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass


async def delete_persisted_message(client: discord.Client, user_id: int):
    """Delete the user's last remembered bot message by channel/message id."""
    state = _load_state()
    meta = state["sessions"].get(str(user_id))
    if not meta:
        return

    try:
        channel_id = int(meta["channel_id"])
        message_id = int(meta["message_id"])
        channel = client.get_channel(channel_id) or await client.fetch_channel(channel_id)
        message = await channel.fetch_message(message_id)
        await safe_delete_message(message)
    except (KeyError, ValueError, discord.NotFound, discord.Forbidden, discord.HTTPException):
        pass
    finally:
        forget_message(user_id)


async def delete_session_message(client: discord.Client, user_id: int, message: Optional[discord.Message] = None):
    """Delete a session message from memory and persisted metadata."""
    await safe_delete_message(message)
    await delete_persisted_message(client, user_id)


def reset_cleanup_task(user_id: int, message: discord.Message):
    """Cancels any existing self-destruct timer and schedules a new one."""
    session = active_sessions.get(user_id)
    if not session:
        return

    # Cancel existing task if running
    old_task = session.get("cleanup_task")
    if old_task and not old_task.done():
        old_task.cancel()

    remember_message(user_id, message)
    message_id = int(message.id)
    session["message_id"] = message_id

    async def _cleanup():
        try:
            await asyncio.sleep(AUTO_DELETE_DELAY)
            # Avoid an old timer deleting/popping a newer session for the same user.
            current_session = active_sessions.get(user_id)
            if current_session and current_session.get("message_id") != message_id:
                return
            await safe_delete_message(message)
            if active_sessions.get(user_id, {}).get("message_id") == message_id:
                active_sessions.pop(user_id, None)
            forget_message(user_id)
        except asyncio.CancelledError:
            raise

    session["cleanup_task"] = asyncio.create_task(_cleanup())


async def _delete_persisted_after(client: discord.Client, user_id: int, delay: float, message_id: int):
    await asyncio.sleep(delay)
    state = _load_state()
    meta = state["sessions"].get(str(user_id))
    if meta and int(meta.get("message_id", 0)) == message_id:
        await delete_persisted_message(client, user_id)


async def cleanup_persisted_sessions_on_start(client: discord.Client):
    """Resume self-destruct cleanup for messages remembered before a restart."""
    now = time.time()
    state = _load_state()
    for user_id, meta in list(state["sessions"].items()):
        try:
            message_id = int(meta["message_id"])
            elapsed = now - float(meta.get("updated_at", 0))
            remaining = AUTO_DELETE_DELAY - elapsed
        except (KeyError, ValueError, TypeError):
            forget_message(int(user_id))
            continue

        if remaining <= 0:
            await delete_persisted_message(client, int(user_id))
        else:
            asyncio.create_task(_delete_persisted_after(client, int(user_id), remaining, message_id))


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
            self.completed = True
            session = active_sessions.pop(self.user_id, None)
            if session and session.get("cleanup_task"):
                session["cleanup_task"].cancel()
            await interaction.response.defer()
            await delete_session_message(interaction.client, self.user_id, interaction.message)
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
            # Refresh self-destruct timer on activity
            reset_cleanup_task(self.user_id, interaction.message)

    def _build_question_message(self, question: Dict) -> str:
        """Build the message text for current step."""
        topic_str = f"  **{self.topic}**" if self.topic and self.topic.strip() else ""
        header = f"{topic_str}\n\n"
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
    await delete_persisted_message(interaction.client, user_id)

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
        self._startup_cleanup_done = False
        # tree is auto-created by commands.Bot
        self.tree.add_command(surrender)

    async def setup_hook(self):
        # Register slash commands
        await self.tree.sync()

    async def on_ready(self):
        if not self._startup_cleanup_done:
            self._startup_cleanup_done = True
            asyncio.create_task(cleanup_persisted_sessions_on_start(self))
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
