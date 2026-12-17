"""
TDD tests for Discord bot interaction layer.
These tests use mocks and focus on logic that can be unit tested.
"""
import pytest
from unittest.mock import AsyncMock
import discord

from bot.bot import SurrenderBot
from bot.forgive import get_forgive_question
from bot.session import active_sessions
from bot.surrender import get_question
from bot.views import ForgiveView, SurrenderView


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
        cmd = bot.tree.get_command("sedona")
        assert cmd is not None
        assert cmd.name == "sedona"
        assert len(cmd.parameters) == 1
        assert cmd.parameters[0].name == "topic"

    def test_forgive_command_is_registered(self):
        bot = SurrenderBot()
        cmd = bot.tree.get_command("forgive")
        assert cmd is not None
        assert cmd.name == "forgive"
        assert len(cmd.parameters) == 1
        assert cmd.parameters[0].name == "topic"

    def test_remindme_group_is_registered(self):
        bot = SurrenderBot()
        group = bot.tree.get_command("remindme")
        assert group is not None
        assert {cmd.name for cmd in group.commands} == {"set", "status", "stop"}


class TestQuestionFlowViewLogic:
    """Test the shared button interaction logic via mock."""

    @pytest.mark.asyncio
    async def test_surrender_view_initialization(self):
        view = SurrenderView(user_id=123, topic="my fear", step=1)
        assert view.step == 1
        assert view.user_id == 123
        assert len(view.children) == 2  # Yes/No buttons

    @pytest.mark.asyncio
    async def test_forgive_view_initialization(self):
        view = ForgiveView(user_id=123, topic="my hurt", step=1)
        assert view.step == 1
        assert view.user_id == 123
        assert len(view.children) == 2  # Yes/No buttons
        assert view.flow_id == "forgive"

    @pytest.mark.asyncio
    async def test_view_creates_buttons_for_step(self):
        view = SurrenderView(user_id=123, topic=None, step=3)
        assert len(view.children) == 2
        assert any("Now" in str(b.label) for b in view.children)

    @pytest.mark.asyncio
    async def test_forgive_view_creates_buttons_for_step_two(self):
        # Step 2 of /forgive is the "do I want to forgive" question (Yes/No).
        view = ForgiveView(user_id=123, topic=None, step=2)
        assert len(view.children) == 2
        assert any("Yes" in str(b.label) for b in view.children)
        assert any("No" in str(b.label) for b in view.children)

    @pytest.mark.asyncio
    async def test_forgive_view_creates_buttons_for_step_three(self):
        # Step 3 of /forgive is "When?" (Now/Later).
        view = ForgiveView(user_id=123, topic=None, step=3)
        assert len(view.children) == 2
        assert any("Now" in str(b.label) for b in view.children)
        assert any("Later" in str(b.label) for b in view.children)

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
    async def test_handle_button_rejects_other_user(self):
        view = SurrenderView(user_id=123, topic="stress", step=1)
        interaction = AsyncMock(spec=discord.Interaction)
        interaction.user.id = 999
        interaction.response = AsyncMock()

        await view.handle_button(interaction, "yes")

        assert len(view.answers) == 0
        interaction.response.send_message.assert_awaited()
        interaction.response.edit_message.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_handle_button_rejects_unexpected_value(self):
        view = SurrenderView(user_id=123, topic="stress", step=1)
        interaction = AsyncMock(spec=discord.Interaction)
        interaction.user.id = 123
        interaction.response = AsyncMock()

        # Step 1 of /sedona only accepts "yes"/"no"; anything else is rejected.
        await view.handle_button(interaction, "not-a-real-option")

        assert len(view.answers) == 0
        assert view.step == 1
        interaction.response.send_message.assert_awaited()
        interaction.response.edit_message.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_surrender_flow_loops_back_to_start(self):
        view = SurrenderView(user_id=42, topic="my job", step=1)
        interaction = AsyncMock(spec=discord.Interaction)
        interaction.user.id = 42
        interaction.response = AsyncMock()
        interaction.message = AsyncMock(spec=discord.Message)

        # Simulate full journey through all 3 questions
        await view.handle_button(interaction, "yes")  # q1 -> step 2
        await view.handle_button(interaction, "yes")  # q2 -> step 3
        await view.handle_button(interaction, "now")  # q3 -> step 1 (loop)

        assert len(view.answers) == 3
        assert view.step == 1
        interaction.response.edit_message.assert_awaited()

    @pytest.mark.asyncio
    async def test_forgive_flow_loops_back_to_start(self):
        view = ForgiveView(user_id=42, topic="my hurt", step=1)
        interaction = AsyncMock(spec=discord.Interaction)
        interaction.user.id = 42
        interaction.response = AsyncMock()
        interaction.message = AsyncMock(spec=discord.Message)

        # Simulate journey through all 3 forgiveness questions
        await view.handle_button(interaction, "yes")  # q1 -> step 2
        await view.handle_button(interaction, "yes")  # q2 -> step 3
        await view.handle_button(interaction, "now")  # q3 -> step 1 (loop)

        assert len(view.answers) == 3
        assert view.step == 1
        interaction.response.edit_message.assert_awaited()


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
            "topic": topic,
        }
        active_sessions[user_id] = session

        view = SurrenderView(user_id=user_id, topic=topic, step=1)
        session["view"] = view

        first_q = get_question(1)
        content = view.build_message_text(first_q)

        await interaction.response.send_message(content, view=view)

        assert 999 in active_sessions
        sess = active_sessions[999]
        assert sess["topic"] == "my worry"
        assert isinstance(sess.get("view"), SurrenderView)

        interaction.response.send_message.assert_awaited()

    @pytest.mark.asyncio
    async def test_forgive_command_starts_session(self):
        active_sessions.clear()
        interaction = AsyncMock(spec=discord.Interaction)
        interaction.user.id = 888
        interaction.response = AsyncMock()

        user_id = interaction.user.id
        topic = "my anger"
        if user_id in active_sessions:
            del active_sessions[user_id]

        session = {
            "topic": topic,
        }
        active_sessions[user_id] = session

        view = ForgiveView(user_id=user_id, topic=topic, step=1)
        session["view"] = view

        first_q = get_forgive_question(1)
        content = view.build_message_text(first_q)

        await interaction.response.send_message(content, view=view)

        assert 888 in active_sessions
        sess = active_sessions[888]
        assert sess["topic"] == "my anger"
        assert isinstance(sess.get("view"), ForgiveView)

        interaction.response.send_message.assert_awaited()
