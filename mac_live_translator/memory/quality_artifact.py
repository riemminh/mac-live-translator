"""Model-artifact checks: arrows, repeated words, leaked English lead-in, a dropped sentence.

HEURISTIC FILTER, NOT A PROOF. These rules catch known TranslateGemma failure shapes; passing them does not mean the
translation is correct. On doubt they reject.
"""

from __future__ import annotations

import re

_MARKER = re.compile(r"-{2,}>|[-=]>|→|\*\*|^\s*#+ ", re.M)
_TOKEN = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")
_SENT = re.compile(r"(?<=[.!?])\s+")
_REDUPLICATED = {"từ", "dần"}  # legitimate Vietnamese doubling: "từ từ", "dần dần"
_FUNCTION = {"the", "to", "of", "and", "is", "are", "we", "you", "please", "can", "will", "that", "this", "in",
             "for", "on", "it", "let", "me", "what", "so", "far"}
LEAK_WORDS = 4


def _words(text: str) -> list[str]:
    return [w.casefold() for w in _TOKEN.findall(text)]


def repeats(words: list[str]) -> int:
    """Count adjacent doubled 1-3 word groups ("very very", "bye bye", "hoàn thành hoàn thành"), skipping Vietnamese doubling."""
    return sum(
        1 for n in (1, 2, 3) for i in range(len(words) - 2 * n + 1)
        if words[i:i + n] == words[i + n:i + 2 * n] and not (n == 1 and words[i] in _REDUPLICATED)
    )


def has_repeat(text: str) -> bool:
    """True when the SOURCE itself repeats a word group on purpose."""
    return repeats(_words(text)) > 0


def _repeated(vi: list[str], en: list[str]) -> bool:
    """More doubled groups in the output than in the source = a model/stitch artifact. Intentional ones pass."""
    return repeats(vi) > repeats(en)


def _leaked(vi: list[str], en: list[str]) -> bool:
    """4 consecutive English words (with a function word) left verbatim inside the Vietnamese output."""
    grams = {tuple(en[i:i + LEAK_WORDS]) for i in range(len(en) - LEAK_WORDS + 1)}
    return any(
        tuple(vi[i:i + LEAK_WORDS]) in grams and _FUNCTION & set(vi[i:i + LEAK_WORDS])
        for i in range(len(vi) - LEAK_WORDS + 1)
    )


def _sentences(text: str, min_words: int) -> int:
    return sum(1 for s in _SENT.split(text.strip()) if len(_words(s)) >= min_words)


def check_artifacts(en: str, vi: str) -> str | None:
    if _MARKER.search(vi) and not _MARKER.search(en):
        return "artifact marker"
    en_w, vi_w = _words(en), _words(vi)
    if _repeated(vi_w, en_w):
        return "repeated words"
    if _leaked(vi_w, en_w):
        return "english leaked"
    en_n = _sentences(en, 3)
    if en_n >= 2 and _sentences(vi, 2) < en_n:
        return "sentence missing"
    return None
