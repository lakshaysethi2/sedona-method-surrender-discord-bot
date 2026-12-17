import pytest
import discord
from unittest.mock import AsyncMock, MagicMock

from bot import reminders, views


@pytest.fixture
def state_file(tmp_path):
    return tmp_path / "reminders_state.json"


def test_record_progress_and_stop(state_file):
    now = 100000.0
    reminders.record_practice(1, now - 13 * 3600, state_file)
    reminders.set_reminder(1, goal=2, hours=12, now=now, path=state_file)
    reminders.record_practice(1, now - 100, state_file)
    progress = reminders.get_progress(1, now=now, path=state_file)
    assert progress["count"] == 1 and progress["remaining"] == 1
    reminders.record_practice(1, now - 1, state_file)
    progress = reminders.get_progress(1, now=now, path=state_file)
    assert progress["done"] is True
    assert "Goal reached" in reminders.build_reminder_text(progress)
    assert reminders.stop_reminder(1, state_file) is True
    assert reminders.get_progress(1, now=now, path=state_file) is None
    assert reminders.stop_reminder(1, state_file) is False


@pytest.mark.asyncio
async def test_send_due_reminders_sends_dm_and_reschedules(state_file):
    now = 400000.0
    reminders.set_reminder(4, goal=5, hours=12, every_minutes=60, now=now, path=state_file)
    reminders.record_practice(4, now - 10, state_file)
    user = AsyncMock()
    client = MagicMock()
    client.get_user.return_value = user
    sent = await reminders.send_due_reminders(client, now=now + 3600, path=state_file)
    assert sent == 1
    user.send.assert_awaited_once()
    assert "1/5" in user.send.call_args.args[0]
    rec = reminders._load_state(state_file)["users"]["4"]
    assert rec["next_reminder_at"] == now + 3600 + 3600


@pytest.mark.asyncio
async def test_reminder_view_presets_and_save(monkeypatch):
    calls = {}
    monkeypatch.setattr(views, "set_reminder", lambda uid, goal, hours, every: calls.update(goal=goal, hours=hours, every=every))
    monkeypatch.setattr(views, "get_progress", lambda uid: None)
    view = views.ReminderView(42)
    assert [btn.label for btn in view.children] == ["Set", "Status", "Stop"]
    interaction = AsyncMock(spec=discord.Interaction)
    interaction.response = AsyncMock()
    await view._show_set(interaction)
    assert view.mode == "set" and view.children[0].label == "50" and view.children[-2].label == "Save"
    await view._pick("goal", 50)(interaction)
    await view._save(interaction)
    assert calls["goal"] == 50 and view.mode == "menu"
