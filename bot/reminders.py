import json
import logging
import os
import time
from pathlib import Path

import discord

logger = logging.getLogger(__name__)

STATE_FILE = Path(os.getenv("REMINDERS_STATE_FILE", "/app/sessions/reminders_state.json"))
MAX_EVENT_AGE = 7 * 24 * 3600
MAX_STATE_BYTES = 100 * 1024
DEFAULT_GOAL = 200
DEFAULT_HOURS = 12
DEFAULT_EVERY_MINUTES = 60


def _load_state(path=STATE_FILE):
    try:
        with path.open(encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, json.JSONDecodeError):
        state = {}
    if not isinstance(state, dict):
        state = {}
    if not isinstance(state.get("users"), dict):
        state["users"] = {}
    return state


def _prune(state, now):
    cutoff = now - MAX_EVENT_AGE
    for uid in list(state["users"]):
        rec = state["users"][uid]
        events = [ts for ts in rec.get("events", []) if ts >= cutoff]
        if "goal" in rec or events:
            rec["events"] = events
        else:
            state["users"].pop(uid)


def _save_state(state, path=STATE_FILE):
    while state["users"] and len(json.dumps(state, separators=(",", ":"))) > MAX_STATE_BYTES:
        oldest = min(state["users"], key=lambda uid: state["users"][uid].get("updated_at", 0))
        state["users"].pop(oldest, None)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_file = path.with_suffix(".tmp")
        tmp_file.write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
        tmp_file.replace(path)
    except OSError:
        logger.warning("Could not save reminders state %s", path)


def record_practice(user_id, now=None, path=STATE_FILE):
    """Record a /sedona or /forgive use as a timestamp only."""
    now = time.time() if now is None else now
    state = _load_state(path)
    rec = state["users"].setdefault(str(user_id), {})
    rec.setdefault("events", []).append(now)
    rec["updated_at"] = now
    _prune(state, now)
    _save_state(state, path)


def set_reminder(user_id, goal=DEFAULT_GOAL, hours=DEFAULT_HOURS, every_minutes=DEFAULT_EVERY_MINUTES, now=None, path=STATE_FILE):
    now = time.time() if now is None else now
    state = _load_state(path)
    rec = state["users"].setdefault(str(user_id), {})
    rec.update(goal=goal, hours=hours, every_minutes=every_minutes,
               next_reminder_at=now + every_minutes * 60, updated_at=now)
    _prune(state, now)
    _save_state(state, path)
    return rec


def stop_reminder(user_id, path=STATE_FILE):
    state = _load_state(path)
    rec = state["users"].get(str(user_id))
    if not rec or "goal" not in rec:
        return False
    state["users"].pop(str(user_id), None)
    _save_state(state, path)
    return True


def _progress_from_rec(rec, now):
    cutoff = now - rec["hours"] * 3600
    count = sum(1 for ts in rec.get("events", []) if ts >= cutoff)
    goal = rec["goal"]
    return {"goal": goal, "hours": rec["hours"], "count": count,
            "remaining": max(0, goal - count), "done": count >= goal}


def get_progress(user_id, now=None, path=STATE_FILE):
    now = time.time() if now is None else now
    rec = _load_state(path)["users"].get(str(user_id))
    if not rec or "goal" not in rec:
        return None
    return _progress_from_rec(rec, now)


def format_progress(progress):
    text = f"{progress['count']}/{progress['goal']} /sedona + /forgive in the last {progress['hours']}h"
    if progress["done"]:
        return f"Goal reached: {text}."
    return f"{text} ({progress['remaining']} to go)."


def build_reminder_text(progress):
    if progress["done"]:
        return f"{format_progress(progress)} Use the Stop button in /remindme."
    return f"Reminder: {format_progress(progress)} Do /sedona or /forgive now."


async def send_due_reminders(client, now=None, path=STATE_FILE):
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
        except discord.HTTPException as exc:
            logger.warning("Reminder DM failed user_id=%s error=%s", uid, exc)
        rec["next_reminder_at"] = now + rec["every_minutes"] * 60
        rec["updated_at"] = now
        changed = True
    if changed:
        _save_state(state, path)
    return sent
