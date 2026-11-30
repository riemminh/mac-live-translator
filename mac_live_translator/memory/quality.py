"""Minimal quality policy for model output before it may be reused. Simple rules, not proof of correctness."""

from __future__ import annotations

import re

_NEG_EN = re.compile(r"\b(not|no|never|none|nothing|nobody|cannot|without)\b|n't\b", re.I)
_NEG_VI = ("không", "chưa", "chẳng", "đừng", "chả", "khỏi", "đâu")
_NUM = re.compile(r"\d+(?:[.,]\d+)*")
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
MAX_LEN = 1000
MAX_RATIO, MIN_RATIO = 4.0, 0.25


def check_quality(en: str, vi: str) -> str | None:
    """Return the reason the pair must not be cached, or None when it passes."""
    if not vi.strip():
        return "empty"
    low = vi.casefold()
    if "<think>" in low or "```" in vi:
        return "unexpected markup"
    if len(vi) > MAX_LEN:
        return "too long"
    if len(en) >= 12 and not MIN_RATIO <= len(vi) / len(en) <= MAX_RATIO:
        return "length ratio"
    if len(en.split()) >= 2 and low.strip(" .!?") == en.casefold().strip(" .!?"):
        return "untranslated copy"
    if sorted(_NUM.findall(en)) != sorted(_NUM.findall(vi)):
        return "number mismatch"
    if _NEG_EN.search(en) and not any(w in low for w in _NEG_VI):
        return "negation lost"
    for name in _names(en):
        if name.casefold() not in low:
            return "proper name missing"
    return None


def _names(en: str) -> list[str]:
    """Capitalized words that are not the first word and not "I" (likely proper names)."""
    words = _WORD.findall(en)
    return [w for w in words[1:] if w[0].isupper() and any(c.islower() for c in w) and w != "I" and not w.startswith("I'")]
