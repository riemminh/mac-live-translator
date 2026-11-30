"""Quality policy for model output before it may be reused.

HEURISTIC FILTER, NOT A PROOF. These rules catch known critical error patterns (lost or added negation, person
reversal, number/quantity order, modality, tense). A pair that passes can still be a wrong translation; this is why
unverified entries stay session-only by default (see engine.TranslationMemory and persistent.PersistentMemory).
"""

from __future__ import annotations

import re

from mac_live_translator.memory.quality_modal import check_modal
from mac_live_translator.memory.quality_neg import check_negation
from mac_live_translator.memory.quality_num import check_numbers
from mac_live_translator.memory.quality_person import check_person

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
    for rule in (check_numbers, check_negation, check_person, check_modal):
        reason = rule(en, vi)
        if reason:
            return reason
    for name in _names(en):
        if name.casefold() not in low:
            return "proper name missing"
    return None


def _names(en: str) -> list[str]:
    """Capitalized words that are not the first word and not "I" (likely proper names)."""
    words = _WORD.findall(en)
    return [w for w in words[1:] if w[0].isupper() and any(c.islower() for c in w) and w != "I" and not w.startswith("I'")]
