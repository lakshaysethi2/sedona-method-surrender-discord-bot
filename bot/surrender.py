"""
Core surrender logic for Sedona Method Surrender to God helper bot.
Pure functions for TDD and testing.
"""

from typing import Dict, Optional

# Define the 3 questions exactly
QUESTIONS = [
    {
        "id": 1,
        "text": "Can I surrender this to God?",
        "options": [
            {"label": "Yes", "value": "yes"},
            {"label": "No", "value": "no"},
        ]
    },
    {
        "id": 2,
        "text": "Do I want to surrender this to God?",
        "options": [
            {"label": "Yes", "value": "yes"},
            {"label": "No", "value": "no"},
        ]
    },
    {
        "id": 3,
        "text": "When?",
        "options": [
            {"label": "Now", "value": "now"},
            {"label": "Later", "value": "later"}
        ]
    },
]

def get_question(step: int) -> Optional[Dict]:
    """Return the question for the given step (1-indexed)."""
    if 1 <= step <= len(QUESTIONS):
        return QUESTIONS[step - 1].copy()
    return None

def get_total_steps() -> int:
    return len(QUESTIONS)
