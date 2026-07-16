"""
TDD Unit tests for the Sedona Surrender to God helper bot.
Tests written first, then implementation follows.
"""
import pytest
from bot.surrender import (
    get_question,
    get_total_steps,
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
