import pytest
from unittest.mock import AsyncMock, MagicMock

from bot import reminders


@pytest.fixture
def state_file(tmp_path):
    return tmp_path / "reminders_state.json"


def test_record_and_progress_counts_practices_in_window(state_file):
    now = 100000.0
    reminders.record_practice(1, now - 13 * 3600, state_file)
    reminders.set_reminder(1, goal=2, hours=12, every_minutes=60, now=now, path=state_file)
    reminders.record_practice(1, now - 100, state_file)
    progress = reminders.get_progress(1, now=now, path=state_file)
    assert progress["count"] == 1
    assert progress["remaining"] == 1
    assert not progress["done"]


def test_progress_ignores_old_events_and_reports_done(state_file):
    now = 200000.0
    reminders.set_reminder(2, goal=1, hours=12, now=now, path=state_file)
    reminders.record_practice(2, now - 12 * 3600 - 1, state_file)
    assert reminders.get_progress(2, now=now, path=state_file)["count"] == 0
    reminders.record_practice(2, now - 1, state_file)
    progress = reminders.get_progress(2, now=now, path=state_file)
    assert progress["done"] is True
    assert "Goal reached" in reminders.build_reminder_text(progress)


def test_stop_reminder(state_file):
    now = 300000.0
    reminders.set_reminder(3, now=now, path=state_file)
    assert reminders.stop_reminder(3, state_file) is True
    assert reminders.get_progress(3, now=now, path=state_file) is None
    assert reminders.stop_reminder(3, state_file) is False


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
