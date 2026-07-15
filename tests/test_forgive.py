"""
TDD Unit tests for the /forgive forgiveness helper.
"""
import pytest
from bot.forgive import (
    get_forgive_question,
    get_forgive_total_steps,
    validate_forgive_answers,
    FORGIVE_QUESTIONS,
)


class TestGetForgiveQuestion:
    def test_returns_first_question(self):
        q = get_forgive_question(1)
        assert q is not None
        assert q["text"] == "In the name of Jesus Christ, can I forgive this?"
        assert len(q["options"]) == 2
        assert q["options"][0]["label"] == "Yes"
        assert q["options"][1]["label"] == "No"

    def test_returns_second_question(self):
        q = get_forgive_question(2)
        assert q is not None
        assert q["text"] == "When?"
        assert len(q["options"]) == 2
        assert q["options"][0]["label"] == "Now"
        assert q["options"][1]["label"] == "Later"

    def test_returns_none_for_invalid_step(self):
        assert get_forgive_question(0) is None
        assert get_forgive_question(3) is None
        assert get_forgive_question(-1) is None

    def test_total_steps_is_two(self):
        assert get_forgive_total_steps() == 2


class TestValidateForgiveAnswers:
    def test_valid_answers(self):
        assert validate_forgive_answers(["yes", "now"]) is True
        assert validate_forgive_answers(["no", "later"]) is True

    def test_invalid_length(self):
        assert validate_forgive_answers(["yes"]) is False
        assert validate_forgive_answers(["yes", "now", "extra"]) is False

    def test_invalid_values(self):
        assert validate_forgive_answers(["yes", "tomorrow"]) is False
        assert validate_forgive_answers(["maybe", "now"]) is False


class TestForgiveQuestionsStructure:
    def test_questions_have_correct_structure(self):
        assert len(FORGIVE_QUESTIONS) == 2
        for q in FORGIVE_QUESTIONS:
            assert "id" in q
            assert "text" in q
            assert "options" in q
            assert isinstance(q["options"], list)
            for opt in q["options"]:
                assert "label" in opt
                assert "value" in opt
