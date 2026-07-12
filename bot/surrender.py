"""
Core surrender logic for Sedona Method Surrender to God helper bot.
Pure functions for TDD and testing.
"""

from typing import List, Dict, Optional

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
            {"label": "Later", "value": "later"},
            {"label": "Oh God please help", "value": "help"},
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

def generate_final_message(answers: List[str], topic: Optional[str] = None) -> str:
    """
    Generate compassionate, encouraging final message based on user's answers.
    answers: list of 3 values e.g. ["yes", "yes", "now"]
    """
    if len(answers) != 3:
        return "Thank you for taking this step. May peace be with you."

    q1, q2, q3 = answers

    topic_text = f" about **{topic}**" if topic and topic.strip() else ""

    base = f"Thank you for sharing{topic_text}.\n\n"

    # Logic for different answer combinations
    if q1 == "yes" and q2 == "yes" and q3 == "now":
        return base + (
            "🙏 Beautiful. You are surrendering it to God **right now**.\n\n"
            "Let it go. Release it fully into His loving hands.\n\n"
            "May you feel the peace and freedom that comes from complete surrender.\n\n"
            "**You are held. You are loved. It is done.**"
        )

    elif q1 == "yes" and q2 == "yes" and q3 == "later":
        return base + (
            "Thank you for being honest. You are willing to surrender it to God.\n\n"
            "When you are ready, return and say 'Now'.\n"
            "God is patient and ready to receive it whenever you are.\n\n"
            "Take a breath. You are not alone."
        )

    elif q1 == "yes" and q2 == "yes" and q3 == "help":
        return base + (
            "Beautiful. You are ready to surrender but asking for help.\n\n"
            "God hears you. 'Oh God please help' is a perfect prayer.\n"
            "Let us together release this to Him:\n\n"
            "💛 *God, I surrender this to You. Please take it. I cannot carry it alone.*\n\n"
            "May grace and peace fill you now."
        )

    elif q1 == "yes" and q2 == "no":
        return base + (
            "Thank you for your honesty.\n\n"
            "It's okay to feel conflicted. The willingness to surrender often grows over time.\n"
            "You have acknowledged that you *can* surrender it. That's powerful.\n\n"
            "When you feel ready to want to, come back.\n"
            "God loves you exactly where you are."
        )

    elif q1 == "no":
        return base + (
            "Thank you for your courage in answering honestly.\n\n"
            "Surrendering to God is a deep and personal choice.\n"
            "It's okay if it doesn't feel possible right now.\n\n"
            "You are loved and valued just as you are.\n"
            "If you'd like to explore more or simply talk about what's on your heart, I'm here."
        )

    elif q2 == "no":
        return base + (
            "Thank you for your honesty.\n\n"
            "It's okay if you don't want to surrender it yet.\n"
            "God is patient. Take your time.\n\n"
            "If you ever change your mind or want support, come back.\n"
            "You are held in love."
        )

    else:
        return base + (
            "Thank you for walking through this process.\n\n"
            "Whatever your answers, know that you are loved.\n"
            "God is always ready to receive whatever you bring to Him.\n\n"
            "May peace find you today."
        )

def validate_answers(answers: List[str]) -> bool:
    """Simple validation helper."""
    if len(answers) != 3:
        return False
    valid_values = {
        "yes", "no", "now", "later", "help"
    }
    return all(a in valid_values for a in answers)
