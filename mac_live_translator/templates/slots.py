"""Strict, total slot parsers for numbers and units. Every parser returns None unless the text is 100% unambiguous.

Number rules (English source text only):
- Digits "0", "12", "3.5". A dot decimal has 1 or 2 fractional digits. Leading zeros are rejected.
- Rejected as ambiguous: any comma ("1,000", "3,5"), and a dot with exactly 3+ fractional digits ("1.000").
- Lowercase words two..twenty, thirty..ninety and "twenty-five" style compounds ("zero"/"one" are not number words,
  see memory.numtokens, the single number-token definition shared with the quality guard). Vietnamese output is digits;
  decimals keep the source "." verbatim (a "," would be read as a thousands separator by some readers).
"""

from __future__ import annotations

from decimal import Decimal

from mac_live_translator.memory.numtokens import DEC, INT, WORD_VALUES
from mac_live_translator.templates.model import Slot

DURATION = {"second": "giây", "minute": "phút", "hour": "giờ", "day": "ngày", "week": "tuần", "month": "tháng",
            "year": "năm"}
DATA = frozenset({"KB", "MB", "GB", "TB"})
METRIC = frozenset({"kg", "km", "ms"})


def parse_number(text: str) -> Slot | None:
    if INT.fullmatch(text):
        return Slot("number", text, int(text), text)
    if DEC.fullmatch(text):
        return Slot("number", text, Decimal(text), text)
    if text in WORD_VALUES:
        return Slot("number", text, WORD_VALUES[text], str(WORD_VALUES[text]))
    return None


def is_one(slot: Slot) -> bool:
    return slot.text == "1"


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
