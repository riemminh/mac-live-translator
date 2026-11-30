"""Model-artifact checks: arrows, repeated words, leaked English lead-in, a dropped sentence.

HEURISTIC FILTER, NOT A PROOF. These rules catch known TranslateGemma failure shapes; passing them does not mean the
translation is correct. On doubt they reject.
"""

from __future__ import annotations

import re

_MARKER = re.compile(r"-{2,}>|[-=]>|→|\*\*|^\s*#+ ", re.M)
_TOKEN = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")
_SENT = re.compile(r"(?<=[.!?])\s+")
_REDUPLICATED = {"từ", "dần", "rất"}  # legitimate Vietnamese doubling: "từ từ", "dần dần"
_FUNCTION = {"the", "to", "of", "and", "is", "are", "we", "you", "please", "can", "will", "that", "this", "in",
             "for", "on", "it", "let", "me", "what", "so", "far"}
LEAK_WORDS = 4


def _words(text: str) -> list[str]:
    return [w.casefold() for w in _TOKEN.findall(text)]


def _repeated(vi: list[str], en: list[str]) -> bool:
    for n in (1, 2, 3):
        for i in range(len(vi) - 2 * n + 1):
            gram = vi[i:i + n]
            if gram != vi[i + n:i + 2 * n] or (n == 1 and gram[0] in _REDUPLICATED):
                continue
            if any(en[j:j + 2 * n] == gram * 2 for j in range(len(en))):
                continue  # the source repeats it too ("very very")
            return True
    return False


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
