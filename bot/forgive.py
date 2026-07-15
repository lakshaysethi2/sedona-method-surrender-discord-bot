"""
Core forgiveness logic for the /forgive command.
Pure functions for TDD and testing.
"""

from typing import List, Dict, Optional

# Define the 2 forgiveness questions exactly.
FORGIVE_QUESTIONS = [
    {
        "id": 1,
        "text": "In the name of Jesus Christ, can I forgive this?",
        "options": [
            {"label": "Yes", "value": "yes"},
            {"label": "No", "value": "no"},
        ]
    },
    {
        "id": 2,
        "text": "When?",
        "options": [
            {"label": "Now", "value": "now"},
            {"label": "Later", "value": "later"}
        ]
    },
]


def get_forgive_question(step: int) -> Optional[Dict]:
    """Return the question for the given step (1-indexed)."""
    if 1 <= step <= len(FORGIVE_QUESTIONS):
        return FORGIVE_QUESTIONS[step - 1].copy()
    return None


def get_forgive_total_steps() -> int:
    return len(FORGIVE_QUESTIONS)


def validate_forgive_answers(answers: List[str]) -> bool:
    """Simple validation helper for the 2-question forgiveness flow."""
    if len(answers) != 2:
        return False
    valid_values = {"yes", "no", "now", "later"}
    return all(a in valid_values for a in answers)
