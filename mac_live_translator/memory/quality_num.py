"""Number and quantity order check. Heuristic filter, NOT a proof of correct translation."""

from __future__ import annotations

import re

_NUM = re.compile(r"\d+(?:[.,]\d+)*")
_TOKEN = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+")
_EN_WORDS = {"two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
             "nine": "9", "ten": "10"}
_VI_WORDS = {"hai": "2", "ba": "3", "bốn": "4", "năm": "5", "sáu": "6", "bảy": "7", "tám": "8", "chín": "9",
             "mười": "10"}
# Anything composed (twenty, hundred, hai mươi, trăm, ...) cannot be read by the tiny tables: digits only.
_COMPOSED = re.compile(
    r"\b(eleven|twelve|\w+teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|"
    r"billion|half|double|triple|dozen|mươi|trăm|nghìn|ngàn|triệu|tỷ|rưỡi|nửa)\b", re.I,
)
_YEAR_NEIGHBOURS = {"mỗi", "hàng", "cả", "nhiều", "những", "vài", "trong", "cuối", "đầu", "hồi", "ngoái", "nay",
                    "sau", "trước", "tới", "qua", "ấy", "đó", "mới", "học", "tài"}


def _en_values(en: str) -> list[str]:
    return [_EN_WORDS.get(t.casefold(), t) for t in _TOKEN.findall(en) if t[0].isdigit() or t.casefold() in _EN_WORDS]


def _vi_values(vi: str) -> list[str]:
    toks = _TOKEN.findall(vi.casefold())
    out = []
    for i, t in enumerate(toks):
        if t[0].isdigit():
            out.append(t)
        elif t in _VI_WORDS:
            near = {toks[j] for j in (i - 1, i + 1) if 0 <= j < len(toks)}
            if t != "năm" or not near & _YEAR_NEIGHBOURS:  # "năm" is also "year"
                out.append(_VI_WORDS[t])
    return out


def check_numbers(en: str, vi: str) -> str | None:
    """Digits must match in value and order. Small spelled numbers (two..ten / hai..mười) count as digits."""
    if _COMPOSED.search(en) or _COMPOSED.search(vi):
        return None if _NUM.findall(en) == _NUM.findall(vi) else "number mismatch"
    return None if _en_values(en) == _vi_values(vi) else "number mismatch"
