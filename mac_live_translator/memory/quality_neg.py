"""Negation check, both directions. Heuristic filter, NOT a proof of correct translation."""

from __future__ import annotations

import re

_NEG_EN = re.compile(r"\b(not|no|never|none|nothing|nobody|nowhere|neither|nor|cannot|without)\b|n't\b", re.I)
# Words that carry a negative meaning without "not": a Vietnamese "không" is then legitimate.
_IMPLICIT_EN = re.compile(
    r"\b(unable|fail\w*|impossible|unlikely|hardly|barely|lack\w*|refus\w*|deny|denied|denies|avoid\w*|"
    r"prevent\w*|unless|missing|absent|incorrect|invalid|inactive|incomplete|inaccurate|insufficient|"
    r"irrelevant|illegal|improper|forbid\w*|prohibit\w*|stop\w*|cancel\w*|un[a-z]{4,}|non[a-z]{3,}|dis[a-z]{4,})\b",
    re.I,
)
_NEG_VI = ("không", "chưa", "chẳng", "đừng", "chả", "khỏi", "đâu", "cấm", "thiếu", "vắng", "miễn", "hết")
_STRICT_VI = re.compile(r"(?<!\w)(không|chưa|chẳng|đừng|chả)(?!\w)")
# Vietnamese compounds that contain a negation word but are not negations.
_NOT_NEG_VI = re.compile(
    r"không gian|không khí|không trung|hàng không|không quân|không ngừng|không ngớt|không sao|không có gì|"
    r"chẳng hạn|chả giò|không những"
)
_TAIL_PARTICLE = re.compile(r"\s*(không|chưa)\s*[?.!]*\s*$")


def has_negation_en(en: str) -> bool:
    return bool(_NEG_EN.search(en))


def check_negation(en: str, vi: str) -> str | None:
    """Reject a lost negation (EN negates, VI does not) or an added one (VI negates, EN does not)."""
    low = _NOT_NEG_VI.sub(" ", vi.casefold())
    if _NEG_EN.search(en) and not any(w in low for w in _NEG_VI):
        return "negation lost"
    if _NEG_EN.search(en) or _IMPLICIT_EN.search(en):
        return None
    if "?" in en or re.search(r"\b(if|whether)\b", en, re.I):
        low = _TAIL_PARTICLE.sub("", low)  # "...không?" / "...chưa?" is a question particle
    if _STRICT_VI.search(low):
        return "negation added"
    return None
