import re
from typing import Literal

QueryIntent = Literal["chitchat", "answerable_from_sources", "needs_web", "ambiguous"]

# Rule-based greeting and pleasantry terms in English and Hindi
CHITCHAT_PATTERNS = {
    "hi", "hello", "hey", "heya", "howdy", "sup", "yo",
    "namaste", "namaskar", "pranam", "kem cho", "kaise ho",
    "thanks", "thank you", "thx", "ty", "thank u", "dhanyawad", "shukriya",
    "ok", "okay", "k", "alright", "fine", "cool", "nice", "great", "awesome",
    "good morning", "good afternoon", "good evening", "good night", "greetings",
    "who are you", "what can you do", "what are you", "help",
}


def is_chitchat_query(query: str) -> bool:
    """Fast pre-filter for chit-chat, greetings, and pleasantries."""
    cleaned = query.strip().lower()
    # Strip punctuation like !, ?, ., commas
    cleaned = re.sub(r"[!?,.:;'\"]+$", "", cleaned).strip()
    cleaned = re.sub(r"^[!?,.:;'\"]+", "", cleaned).strip()

    if cleaned in CHITCHAT_PATTERNS:
        return True

    # Also handle combinations like "hey there", "hello assistant", "ok thanks"
    words = cleaned.split()
    if len(words) <= 3:
        if any(w in CHITCHAT_PATTERNS for w in words):
            if words[0] in ("hi", "hello", "hey", "namaste", "thanks", "ok"):
                return True

    return False


def classify_query_intent(query: str, mode: str = "auto") -> QueryIntent:
    """
    Classify query intent according to Section A4:
    - chitchat: greetings, thanks, ok, who are you
    - needs_web: explicit web mode or web-oriented queries
    - answerable_from_sources: default for study inquiries
    """
    if is_chitchat_query(query):
        return "chitchat"

    if mode == "web_only":
        return "needs_web"

    return "answerable_from_sources"
