"""Strict, total slot parsers for numbers and units. Every parser returns None unless the text is 100% unambiguous.

Number rules (English source text only):
- Digits "0", "12", "3.5". A dot decimal has 1 or 2 fractional digits. Leading zeros are rejected.
- Rejected as ambiguous: any comma ("1,000", "3,5"), and a dot with exactly 3+ fractional digits ("1.000").
- Words zero..twenty, thirty..ninety and "twenty-five" style compounds. Vietnamese output is always digits;
  decimals keep the source "." verbatim (a "," would be read as a thousands separator by some readers).
"""

from __future__ import annotations

import re
from decimal import Decimal

from mac_live_translator.templates.model import Slot

MAX_DIGITS = 9
_INT = re.compile(rf"(?:0|[1-9]\d{{0,{MAX_DIGITS - 1}}})")
_DEC = re.compile(rf"(?:0|[1-9]\d{{0,{MAX_DIGITS - 1}}})\.\d{{1,2}}")
_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
         "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]
_WORDS = {w: i for i, w in enumerate(_ONES)}
_TENS = {"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_WORDS.update(_TENS)
for _t, _v in [("twenty", 20), *_TENS.items()]:
    for _o in range(1, 10):
        _WORDS[f"{_t}-{_ONES[_o]}"] = _v + _o

DURATION = {"second": "giây", "minute": "phút", "hour": "giờ", "day": "ngày", "week": "tuần", "month": "tháng",
            "year": "năm"}
DATA = frozenset({"KB", "MB", "GB", "TB"})
METRIC = frozenset({"kg", "km", "ms"})


def parse_number(text: str) -> Slot | None:
    if _INT.fullmatch(text):
        return Slot("number", text, int(text), text)
    if _DEC.fullmatch(text):
        return Slot("number", text, Decimal(text), text)
    if text in _WORDS:
        return Slot("number", text, _WORDS[text], str(_WORDS[text]))
    return None


def is_one(slot: Slot) -> bool:
    return slot.text in ("1", "one")


def parse_duration_unit(text: str) -> Slot | None:
    """value = (singular unit, is_plural). Only the exact regular forms: "day", "days"."""
    base, plural = (text[:-1], True) if text.endswith("s") else (text, False)
    if base not in DURATION:
        return None
    return Slot("duration_unit", text, (base, plural), DURATION[base])


def parse_data_unit(text: str) -> Slot | None:
    return Slot("data_unit", text, text, text) if text in DATA else None


def parse_unit(text: str) -> Slot | None:
    """Duration, data size or metric unit. Metric/data units are invariant and kept verbatim."""
    if text in METRIC:
        return Slot("unit", text, text, text)
    return parse_duration_unit(text) or parse_data_unit(text)
