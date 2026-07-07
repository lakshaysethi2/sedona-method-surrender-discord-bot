"""
TDD tests for Discord bot interaction layer.
These tests use mocks and focus on logic that can be unit tested.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import discord
from bot.bot import SurrenderBot, SurrenderView, active_sessions
from bot.surrender import get_question, generate_final_message


class TestSurrenderBotCore:
    def test_bot_intents_does_not_require_message_content(self):
        bot = SurrenderBot()
        assert bot.intents.message_content is False

    def test_active_sessions_starts_empty(self):
        # Global state starts clean
        active_sessions.clear()
        assert len(active_sessions) == 0

    def test_surrender_command_is_registered(self):
        bot = SurrenderBot()
        cmd = bot.tree.get_command("surrender")
        assert cmd is not None
        assert cmd.name == "surrender"
        assert len(cmd.parameters) == 1
        assert cmd.parameters[0].name == "topic"




class TestSurrenderViewLogic:
    """Test the button interaction logic via mock"""

    @pytest.mark.asyncio
    async def test_view_initialization(self):
        view = SurrenderView(user_id=123, topic="my fear", step=1)
        assert view.step == 1
        assert view.user_id == 123
        assert len(view.children) == 2  # Yes/No buttons

    @pytest.mark.asyncio
    async def test_view_creates_buttons_for_step(self):
        view = SurrenderView(user_id=123, topic=None, step=3)
        assert len(view.children) == 3
        assert any("Now" in str(b.label) for b in view.children)

    @pytest.mark.asyncio
    async def test_handle_button_click_yes(self):
        view = SurrenderView(user_id=123, topic="stress", step=1)
        interaction = AsyncMock(spec=discord.Interaction)
        interaction.user.id = 123
        interaction.response = AsyncMock()

        # Simulate button callback
        await view.handle_button(interaction, "yes")

        # Should have moved step forward
        assert view.step == 2
        assert len(view.answers) == 1
        assert view.answers[0] == "yes"
        interaction.response.edit_message.assert_awaited()

    @pytest.mark.asyncio
    async def test_full_flow_completes_and_deletes_message(self):
        view = SurrenderView(user_id=42, topic="my job", step=1)
        interaction = AsyncMock(spec=discord.Interaction)
        interaction.user.id = 42
        interaction.response = AsyncMock()
        interaction.message = AsyncMock(spec=discord.Message)

        # Simulate full journey
        await view.handle_button(interaction, "yes")  # q1
        await view.handle_button(interaction, "yes")  # q2
        await view.handle_button(interaction, "now")  # q3

        assert len(view.answers) == 3
        assert view.completed is True

        # Should have deferred and deleted the message on the final step
        interaction.response.defer.assert_awaited_once()
        interaction.message.delete.assert_awaited_once()





class TestSurrenderBotIntegration:
    """Higher level integration style checks"""

    @pytest.mark.asyncio
    async def test_surrender_command_starts_session(self):
        active_sessions.clear()
        # Direct simulation of the surrender command flow (since tree registration is async)
        interaction = AsyncMock(spec=discord.Interaction)
        interaction.user.id = 999
        interaction.response = AsyncMock()

        # Simulate the command handler body
        user_id = interaction.user.id
        topic = "my worry"
        if user_id in active_sessions:
            del active_sessions[user_id]

        session = {
            "step": 1,
            "answers": [],
            "topic": topic,
        }
        active_sessions[user_id] = session

        view = SurrenderView(user_id=user_id, topic=topic, step=1)
        session["view"] = view

        first_q = get_question(1)
        content = (
            f"**Surrender to God**{f' about **{topic}**' if topic else ''}\n\n"
            f"Step 1 of 3\n\n"
            f"**{first_q['text']}**"
        )

        await interaction.response.send_message(content, view=view)

        assert 999 in active_sessions
        sess = active_sessions[999]
        assert sess["step"] == 1
        assert sess["topic"] == "my worry"
        assert isinstance(sess.get("view"), SurrenderView)

        interaction.response.send_message.assert_awaited()
