"""Number and quantity order check. Heuristic filter, NOT a proof of correct translation.

Token definitions live in memory.numtokens (shared with the template slot parsers).
"""

from __future__ import annotations

import re

from mac_live_translator.memory.numtokens import PERCENT_VI, en_values, vi_values

_NUM = re.compile(r"\d+(?:[.,]\d+)*")
# Anything composed (hundred, hai mươi, trăm, ...) cannot be read by the tiny tables: digits only.
_COMPOSED = re.compile(
    r"\b(hundred|thousand|million|billion|half|double|triple|dozen|mươi|trăm|nghìn|ngàn|triệu|tỷ|rưỡi|nửa)\b",
    re.I,
)


def check_numbers(en: str, vi: str) -> str | None:
    """Number tokens must match in value and order. Spelled numbers (two..ninety-nine) count as digits."""
    vi_plain = PERCENT_VI.sub("%", vi)  # "phần trăm" is "percent", not the number "trăm"
    if _COMPOSED.search(en) or _COMPOSED.search(vi_plain):
        return None if _NUM.findall(en) == _NUM.findall(vi) else "number mismatch"
    return None if en_values(en) == vi_values(vi) else "number mismatch"
