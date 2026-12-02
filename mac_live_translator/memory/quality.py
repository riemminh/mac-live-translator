"""Quality policy for model output before it may be reused.

HEURISTIC FILTER, NOT A PROOF. These rules catch known critical error patterns (lost or added negation, person
reversal, number/quantity order, modality, tense). A pair that passes can still be a wrong translation; this is why
unverified entries stay session-only by default (see engine.TranslationMemory and persistent.PersistentMemory).
"""

from __future__ import annotations

import re

from mac_live_translator.memory.quality_artifact import check_artifacts
from mac_live_translator.memory.quality_modal import check_modal
from mac_live_translator.memory.quality_neg import check_negation
from mac_live_translator.memory.quality_num import check_numbers
from mac_live_translator.memory.quality_person import check_person
from mac_live_translator.memory.quality_time import check_time_words
from mac_live_translator.memory.timeloc import MONTHS, WEEKDAYS

_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
_MONTH_DAY = re.compile(r"\b([A-Z][a-z]+) \d{1,2}(?:st|nd|rd|th)?\b")
_SENTENCE_START = re.compile(r"[.!?]\s+([A-Za-z][A-Za-z'-]*)")
_COMMON_CAPS = {"English", "Vietnamese", "OK", "Okay", "Mr", "Mrs", "Ms", "Dr"}  # shortcut: tiny list, extend on evidence
_CLOCK_GAP = re.compile(r"(?<=\d)\s*:\s+(?=\d)|(?<=\d)\s+:(?=\d)")  # EnViT5 writes "3: 30"; compared as 3:30
MAX_LEN = 1000
MAX_RATIO, MIN_RATIO = 4.0, 0.25


def check_quality(en: str, vi: str) -> str | None:
    """Return the reason the pair must not be cached, or None when it passes.

    The Vietnamese text is only normalized for comparison ("3: 30" reads as 3:30); the shown text is never changed.
    """
    vi = _CLOCK_GAP.sub(":", vi)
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
    for rule in (check_artifacts, check_numbers, check_time_words, check_negation, check_person, check_modal):
        reason = rule(en, vi)
        if reason:
            return reason
    for name in _names(en):
        if not re.search(rf"(?<!\w){re.escape(name.casefold())}(?!\w)", low):
            return "proper name missing"
    return None


def _stem(word: str) -> str:
    """An English plural of an abbreviation ("PMs", "GBs") is checked as its stem: Vietnamese has no plural -s."""
    return word[:-1] if re.fullmatch(r"[A-Z]{2,}s", word) else word


def _names(en: str) -> list[str]:
    """Capitalized words that are not the first word and not "I" (likely proper names).

    Weekdays and months before a day number are checked by quality_time / quality_num (they may be localized).
    """
    starts = {m for m in _SENTENCE_START.findall(en)}
    words = _WORD.findall(en)
    dated = {m for m in _MONTH_DAY.findall(en) if m in MONTHS}
    skip = dated | set(WEEKDAYS)
    return [_stem(w) for w in words[1:]
            if w not in skip and w not in starts and w not in _COMMON_CAPS and w[0].isupper() and any(c.islower() for c in w) and w != "I" and not w.startswith("I'")]
