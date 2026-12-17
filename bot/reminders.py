"""
Practice goal tracking and DM reminders for /remindme.
State stores only user ids, timestamps, and goal settings (no message content).
"""
import json
import logging
import os
import time
from pathlib import Path
from typing import Dict, Optional

import discord

logger = logging.getLogger(__name__)

STATE_FILE = Path(os.getenv("REMINDERS_STATE_FILE", "/app/sessions/reminders_state.json"))
MAX_EVENT_AGE = 7 * 24 * 3600  # Max goal window is 168 hours.
MAX_STATE_BYTES = 100 * 1024
DEFAULT_GOAL = 200
DEFAULT_HOURS = 12
DEFAULT_EVERY_MINUTES = 60


def _load_state(path: Path = STATE_FILE) -> Dict:
    try:
        with path.open("r", encoding="utf-8") as f:
            state = json.load(f)
    except FileNotFoundError:
        state = {}
    except (json.JSONDecodeError, OSError):
        logger.warning("Could not read reminders state %s", path, exc_info=True)
        state = {}
    if not isinstance(state, dict):
        state = {}
    if not isinstance(state.get("users"), dict):
        state["users"] = {}
    return state


def _prune(state: Dict, now: float) -> None:
    cutoff = now - MAX_EVENT_AGE
    for uid in list(state["users"]):
        rec = state["users"][uid]
        events = [float(ts) for ts in rec.get("events", []) if float(ts) >= cutoff]
        if "goal" in rec or events:
            rec["events"] = events
        else:
            state["users"].pop(uid)


def _save_state(state: Dict, path: Path = STATE_FILE) -> bool:
    while state["users"]:
        payload = json.dumps(state, separators=(",", ":")).encode("utf-8")
        if len(payload) <= MAX_STATE_BYTES:
            break
        oldest = min(state["users"], key=lambda uid: state["users"][uid].get("updated_at", 0))
        state["users"].pop(oldest, None)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_file = path.with_suffix(".tmp")
        with tmp_file.open("w", encoding="utf-8") as f:
            json.dump(state, f, separators=(",", ":"))
        tmp_file.replace(path)
        return True
    except OSError:
        logger.warning("Could not save reminders state to %s", path, exc_info=True)
        return False


def record_practice(user_id: int, now: Optional[float] = None, path: Path = STATE_FILE) -> None:
    """Record a /sedona or /forgive use as a timestamp only."""
    now = time.time() if now is None else now
    state = _load_state(path)
    rec = state["users"].setdefault(str(user_id), {})
    rec.setdefault("events", []).append(now)
    rec["updated_at"] = now
    _prune(state, now)
    _save_state(state, path)


def set_reminder(
    user_id: int,
    goal: int = DEFAULT_GOAL,
    hours: int = DEFAULT_HOURS,
    every_minutes: int = DEFAULT_EVERY_MINUTES,
    now: Optional[float] = None,
    path: Path = STATE_FILE,
) -> Dict:
    now = time.time() if now is None else now
    state = _load_state(path)
    rec = state["users"].setdefault(str(user_id), {})
    rec.update({
        "goal": goal,
        "hours": hours,
        "every_minutes": every_minutes,
        "next_reminder_at": now + every_minutes * 60,
        "updated_at": now,
    })
    _prune(state, now)
    _save_state(state, path)
    return rec


def stop_reminder(user_id: int, path: Path = STATE_FILE) -> bool:
    state = _load_state(path)
    rec = state["users"].get(str(user_id))
    if not rec or "goal" not in rec:
        return False
    state["users"].pop(str(user_id), None)
    _save_state(state, path)
    return True


def _progress_from_rec(rec: Dict, now: float) -> Dict:
    cutoff = now - rec["hours"] * 3600
    count = sum(1 for ts in rec.get("events", []) if ts >= cutoff)
    goal = rec["goal"]
    return {
        "goal": goal,
        "hours": rec["hours"],
        "count": count,
        "remaining": max(0, goal - count),
        "done": count >= goal,
    }


def get_progress(user_id: int, now: Optional[float] = None, path: Path = STATE_FILE) -> Optional[Dict]:
    now = time.time() if now is None else now
    rec = _load_state(path)["users"].get(str(user_id))
    if not rec or "goal" not in rec:
        return None
    return _progress_from_rec(rec, now)


def format_progress(progress: Dict) -> str:
    text = f"{progress['count']}/{progress['goal']} /sedona + /forgive in the last {progress['hours']}h"
    if progress["done"]:
        return f"Goal reached: {text}."
    return f"{text} ({progress['remaining']} to go)."


def build_reminder_text(progress: Dict) -> str:
    if progress["done"]:
        return f"{format_progress(progress)} Use /remindme stop to stop reminders."
    return f"Reminder: {format_progress(progress)} Do /sedona or /forgive now."


async def send_due_reminders(client, now: Optional[float] = None, path: Path = STATE_FILE) -> int:
    now = time.time() if now is None else now
    state = _load_state(path)
    _prune(state, now)
    changed = False
    sent = 0
    for uid, rec in list(state["users"].items()):
        if "goal" not in rec or rec.get("next_reminder_at", 0) > now:
            continue
        try:
            user = client.get_user(int(uid)) or await client.fetch_user(int(uid))
            await user.send(build_reminder_text(_progress_from_rec(rec, now)))
            sent += 1
        except (discord.Forbidden, discord.NotFound, discord.HTTPException) as exc:
            logger.warning("Reminder DM failed user_id=%s error=%s", uid, exc)
        rec["next_reminder_at"] = now + rec["every_minutes"] * 60
        rec["updated_at"] = now
        changed = True
    if changed:
        _save_state(state, path)
    return sent
