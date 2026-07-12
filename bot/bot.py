"""
Main Discord bot implementation for Sedona Method Surrender to God helper.
Implements the exact 3-question flow with buttons using discord.py.
TDD-first implementation.
"""
import os
import json
import time
import logging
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
STATE_FILE = Path(os.getenv("SEDONA_STATE_FILE", "/app/sessions/sedona_state.json"))
MAX_STATE_BYTES = 100 * 1024
logger = logging.getLogger(__name__)

# Simple in-memory session store (per user)
# { user_id: {"step": int, "answers": list, "topic": str, "view": SurrenderView, "message": Message, "message_id": int, "cleanup_task": Task} }
active_sessions: Dict[int, Dict] = {}


def _load_state() -> Dict:
    """Load small persisted message metadata used only for cleanup after restarts."""
    try:
        with STATE_FILE.open("r", encoding="utf-8") as f:
            state = json.load(f)
    except FileNotFoundError:
        state = {}
    except json.JSONDecodeError:
        logger.warning("State file is invalid JSON; starting with empty state", exc_info=True)
        state = {}
    except OSError:
        logger.warning("Could not read state file %s", STATE_FILE, exc_info=True)
        state = {}
    if not isinstance(state, dict):
        state = {}
    sessions = state.get("sessions")
    if not isinstance(sessions, dict):
        state["sessions"] = {}
    return state


def _save_state(state: Dict) -> bool:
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

    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp_file = STATE_FILE.with_suffix(".tmp")
        with tmp_file.open("w", encoding="utf-8") as f:
            json.dump(state, f, separators=(",", ":"))
        tmp_file.replace(STATE_FILE)
        logger.debug("Saved cleanup state: sessions=%s file=%s", len(sessions), STATE_FILE)
        return True
    except OSError:
        # Persistence is best-effort; never let cleanup metadata break the bot flow.
        logger.warning("Could not save cleanup state to %s", STATE_FILE, exc_info=True)
        return False


def remember_message(user_id: int, message: discord.Message):
    """Remember the latest bot message for a user so a restart can still delete it."""
    state = _load_state()
    state["sessions"][str(user_id)] = {
        "channel_id": int(message.channel.id),
        "message_id": int(message.id),
        "updated_at": time.time(),
    }
    if _save_state(state):
        logger.info(
            "Remembered cleanup target user_id=%s channel_id=%s message_id=%s",
            user_id,
            message.channel.id,
            message.id,
        )
    else:
        logger.warning(
            "Cleanup target is in memory only; persistence failed user_id=%s channel_id=%s message_id=%s",
            user_id,
            message.channel.id,
            message.id,
        )


def forget_message(user_id: int):
    state = _load_state()
    if state["sessions"].pop(str(user_id), None) is not None:
        if _save_state(state):
            logger.info("Forgot cleanup target user_id=%s", user_id)


async def safe_delete_message(message: Optional[discord.Message], reason: str = "unknown") -> bool:
    """Safely delete a message without raising exceptions if already deleted."""
    if not message:
        logger.info("Delete skipped: no message reason=%s", reason)
        return False

    message_id = getattr(message, "id", None)
    channel = getattr(message, "channel", None)
    channel_id = getattr(channel, "id", None)
    try:
        await message.delete()
        logger.info("Deleted message reason=%s channel_id=%s message_id=%s", reason, channel_id, message_id)
        return True
    except discord.NotFound:
        logger.info("Delete skipped: message not found reason=%s channel_id=%s message_id=%s", reason, channel_id, message_id)
        return True
    except discord.Forbidden:
        logger.warning("Delete failed: forbidden reason=%s channel_id=%s message_id=%s", reason, channel_id, message_id)
    except discord.HTTPException as exc:
        logger.warning(
            "Delete failed: http reason=%s channel_id=%s message_id=%s status=%s code=%s text=%s",
            reason,
            channel_id,
            message_id,
            getattr(exc, "status", None),
            getattr(exc, "code", None),
            getattr(exc, "text", None),
        )
    return False


async def delete_persisted_message(client: discord.Client, user_id: int) -> bool:
    """Delete the user's last remembered bot message by channel/message id."""
    state = _load_state()
    meta = state["sessions"].get(str(user_id))
    if not meta:
        logger.info("No persisted cleanup target user_id=%s", user_id)
        return False

    should_forget = False
    logger.info("Deleting persisted cleanup target user_id=%s meta=%s", user_id, meta)
    try:
        channel_id = int(meta["channel_id"])
        message_id = int(meta["message_id"])
        channel = client.get_channel(channel_id)
        if channel and hasattr(channel, "get_partial_message"):
            message = channel.get_partial_message(message_id)
            logger.info("Using cached partial cleanup message user_id=%s channel_id=%s message_id=%s", user_id, channel_id, message_id)
        else:
            # Do not fetch the channel here: fetch_channel can fail with 403 Missing Access
            # even when deleting by channel/message route would work for the bot's own message.
            messageable = client.get_partial_messageable(channel_id)
            message = messageable.get_partial_message(message_id)
            logger.info("Using uncached partial cleanup message user_id=%s channel_id=%s message_id=%s", user_id, channel_id, message_id)
        should_forget = await safe_delete_message(message, reason="persisted_cleanup")
    except (KeyError, ValueError, TypeError):
        logger.warning("Bad persisted cleanup metadata user_id=%s meta=%s", user_id, meta, exc_info=True)
        should_forget = True
    except discord.NotFound:
        logger.info("Persisted cleanup target not found user_id=%s channel_id=%s message_id=%s", user_id, meta.get("channel_id"), meta.get("message_id"))
        should_forget = True
    except discord.Forbidden:
        logger.warning("Persisted cleanup forbidden user_id=%s meta=%s", user_id, meta, exc_info=True)
    except discord.HTTPException:
        logger.warning("Persisted cleanup HTTP error user_id=%s meta=%s", user_id, meta, exc_info=True)

    if should_forget:
        forget_message(user_id)
    else:
        logger.warning("Keeping persisted cleanup target for retry user_id=%s meta=%s", user_id, meta)
    return should_forget


async def delete_session_message(client: discord.Client, user_id: int, message: Optional[discord.Message] = None):
    """Delete a session message from memory and persisted metadata."""
    await safe_delete_message(message, reason="session_cleanup")
    await delete_persisted_message(client, user_id)


def reset_cleanup_task(user_id: int, message: discord.Message):
    """Cancels any existing self-destruct timer and schedules a new one."""
    session = active_sessions.get(user_id)
    if not session:
        logger.warning("Cleanup timer not scheduled: no active session user_id=%s message_id=%s", user_id, getattr(message, "id", None))
        return

    # Cancel existing task if running
    old_task = session.get("cleanup_task")
    if old_task and not old_task.done():
        old_task.cancel()
        logger.info("Cancelled previous cleanup timer user_id=%s", user_id)

    remember_message(user_id, message)
    message_id = int(message.id)
    session["message_id"] = message_id

    logger.info("Scheduled cleanup timer user_id=%s message_id=%s delay=%s", user_id, message_id, AUTO_DELETE_DELAY)

    async def _cleanup():
        try:
            logger.info("Cleanup timer sleeping user_id=%s message_id=%s delay=%s", user_id, message_id, AUTO_DELETE_DELAY)
            await asyncio.sleep(AUTO_DELETE_DELAY)
            logger.info("Cleanup timer fired user_id=%s message_id=%s", user_id, message_id)
            # Avoid an old timer deleting/popping a newer session for the same user.
            current_session = active_sessions.get(user_id)
            if current_session and current_session.get("message_id") != message_id:
                logger.info(
                    "Cleanup timer skipped stale message user_id=%s timer_message_id=%s current_message_id=%s",
                    user_id,
                    message_id,
                    current_session.get("message_id"),
                )
                return
            deleted = await safe_delete_message(message, reason="timer")
            if deleted:
                if active_sessions.get(user_id, {}).get("message_id") == message_id:
                    active_sessions.pop(user_id, None)
                forget_message(user_id)
            else:
                logger.warning("Timer cleanup did not delete message; keeping session for retry user_id=%s message_id=%s", user_id, message_id)
        except asyncio.CancelledError:
            logger.info("Cleanup timer cancelled user_id=%s message_id=%s", user_id, message_id)
            raise

    session["cleanup_task"] = asyncio.create_task(_cleanup())


async def _delete_persisted_after(client: discord.Client, user_id: int, delay: float, message_id: int):
    logger.info("Scheduled persisted cleanup user_id=%s message_id=%s delay=%s", user_id, message_id, delay)
    await asyncio.sleep(delay)
    logger.info("Persisted cleanup timer fired user_id=%s message_id=%s", user_id, message_id)
    state = _load_state()
    meta = state["sessions"].get(str(user_id))
    if meta and int(meta.get("message_id", 0)) == message_id:
        await delete_persisted_message(client, user_id)


async def cleanup_persisted_sessions_on_start(client: discord.Client):
    """Resume self-destruct cleanup for messages remembered before a restart."""
    now = time.time()
    state = _load_state()
    logger.info("Startup cleanup check sessions=%s", len(state["sessions"]))
    for user_id, meta in list(state["sessions"].items()):
        try:
            message_id = int(meta["message_id"])
            elapsed = now - float(meta.get("updated_at", 0))
            remaining = AUTO_DELETE_DELAY - elapsed
        except (KeyError, ValueError, TypeError):
            state["sessions"].pop(user_id, None)
            _save_state(state)
            continue

        user_id_int = int(user_id)
        logger.info(
            "Startup cleanup target user_id=%s message_id=%s elapsed=%.2f remaining=%.2f",
            user_id_int,
            message_id,
            elapsed,
            remaining,
        )
        if remaining <= 0:
            await delete_persisted_message(client, user_id_int)
        else:
            asyncio.create_task(_delete_persisted_after(client, user_id_int, remaining, message_id))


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
                style=discord.ButtonStyle.secondary if option["value"] in ("no", "later") else discord.ButtonStyle.primary,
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

        logger.info("Button pressed user_id=%s step=%s value=%s", self.user_id, self.step, value)

        # Record answer
        self.answers.append(value)

        # Progress step
        self.step += 1

        if self.step > get_total_steps():
            # Endless loop: after answering "When?", return to question 1.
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
            # Refresh self-destruct timer on activity. Prefer the originally sent
            # channel message object so delete() uses the bot-owned message path.
            session = active_sessions.get(self.user_id, {})
            reset_cleanup_task(self.user_id, session.get("message", interaction.message))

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
    logger.info("/sedona received user_id=%s interaction_id=%s", user_id, getattr(interaction, "id", None))

    await interaction.response.send_message("Starting Sedona…", ephemeral=True, delete_after=5)

    # Delete previous session and message if they exist
    old_session = active_sessions.pop(user_id, None)
    old_deleted = False
    if old_session:
        logger.info("Found in-memory old session user_id=%s keys=%s", user_id, list(old_session.keys()))
        if "cleanup_task" in old_session:
            old_session["cleanup_task"].cancel()
        if "message" in old_session:
            old_deleted = await safe_delete_message(old_session["message"], reason="new_sedona_in_memory_old")

    if old_deleted:
        forget_message(user_id)
    else:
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

    try:
        message = await interaction.channel.send(content, view=view)
        logger.info(
            "/sedona channel message sent user_id=%s channel_id=%s message_id=%s",
            user_id,
            message.channel.id,
            message.id,
        )
    except discord.Forbidden:
        # Some channels allow slash-command responses but do not allow the bot to send
        # normal channel messages. Fall back so /sedona still works; in-memory
        # self-destruct should work, but cleanup after a full container down/up needs
        # normal bot channel access to delete by channel/message id.
        logger.info(
            "Channel send forbidden; falling back to interaction followup user_id=%s channel_id=%s",
            user_id,
            getattr(interaction.channel, "id", None),
        )
        message = await interaction.followup.send(content, view=view, wait=True)
        logger.info(
            "/sedona followup message sent user_id=%s channel_id=%s message_id=%s",
            user_id,
            getattr(message.channel, "id", None),
            message.id,
        )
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
