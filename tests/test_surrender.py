"""
TDD Unit tests for the Sedona Surrender to God helper bot.
Tests written first, then implementation follows.
"""
import pytest
from bot.surrender import (
    get_question,
    get_total_steps,
    generate_final_message,
    validate_answers,
    QUESTIONS
)


class TestGetQuestion:
    def test_returns_first_question(self):
        q = get_question(1)
        assert q is not None
        assert q["text"] == "Can I surrender this to God?"
        assert len(q["options"]) == 2
        assert q["options"][0]["label"] == "Yes"

    def test_returns_second_question(self):
        q = get_question(2)
        assert q is not None
        assert q["text"] == "Do I want to surrender this to God?"

    def test_returns_third_question(self):
        q = get_question(3)
        assert q is not None
        assert q["text"] == "When?"
        assert len(q["options"]) == 2
        assert q["options"][0]["label"] == "Now"
        assert q["options"][1]["label"] == "Later"

    def test_returns_none_for_invalid_step(self):
        assert get_question(0) is None
        assert get_question(4) is None
        assert get_question(-1) is None

    def test_total_steps_is_three(self):
        assert get_total_steps() == 3


class TestGenerateFinalMessage:
    def test_full_yes_now(self):
        msg = generate_final_message(["yes", "yes", "now"], "my anxiety")
        assert "surrendering it to God **right now**" in msg
        assert "my anxiety" in msg
        assert "It is done" in msg

    def test_yes_yes_later(self):
        msg = generate_final_message(["yes", "yes", "later"])
        assert "willing to surrender" in msg
        assert "When you are ready" in msg

    def test_yes_yes_help(self):
        msg = generate_final_message(["yes", "yes", "help"], topic="my worry")
        assert "Oh God please help" in msg or "asking for help" in msg
        assert "God, I surrender" in msg

    def test_yes_no(self):
        msg = generate_final_message(["yes", "no", "now"])
        assert "conflicted" in msg.lower() or "willing" in msg.lower()

    def test_no_any(self):
        msg = generate_final_message(["no", "yes", "now"])
        assert "courage" in msg.lower() or "honesty" in msg.lower()

    def test_yes_no_later(self):
        msg = generate_final_message(["yes", "no", "later"])
        assert "conflicted" in msg.lower() or "willing" in msg.lower() or "ready to want" in msg.lower()

    def test_fallback(self):
        msg = generate_final_message(["yes", "yes", "now"], None)
        assert "Thank you" in msg
        assert "surrender" in msg.lower()

    def test_no_topic(self):
        msg = generate_final_message(["yes", "yes", "now"])
        assert "about" not in msg or "**" not in msg.split("about")[0] if "about" in msg else True


class TestValidateAnswers:
    def test_valid_answers(self):
        assert validate_answers(["yes", "yes", "now"]) is True
        assert validate_answers(["no", "yes", "help"]) is True

    def test_invalid_length(self):
        assert validate_answers(["yes", "yes"]) is False
        assert validate_answers(["yes", "yes", "now", "extra"]) is False

    def test_invalid_values(self):
        assert validate_answers(["yes", "yes", "tomorrow"]) is False
        assert validate_answers(["maybe", "yes", "now"]) is False


class TestQuestionsStructure:
    def test_questions_have_correct_structure(self):
        assert len(QUESTIONS) == 3
        for q in QUESTIONS:
            assert "id" in q
            assert "text" in q
            assert "options" in q
            assert isinstance(q["options"], list)
            for opt in q["options"]:
                assert "label" in opt
                assert "value" in opt
