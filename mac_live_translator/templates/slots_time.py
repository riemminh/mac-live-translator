"""Strict clock-time and date parsers. Output is the source span verbatim (safest: cannot change meaning).

Time: "3 PM", "3:30 pm", "3PM", or 24h "15:00" (hour 13-23 or "00"). "3:30" / "10:00" without AM/PM is
ambiguous (12h vs 24h) and rejected. Optional trailing timezone from a fixed list, kept verbatim.
Date: "March 5", "March 5th" (ordinal suffix must be exact, day must exist in that month) or a weekday name.
Numeric dates ("03/04", "3-4") are ambiguous (dd/mm vs mm/dd) and rejected. Dates stay in English in the
Vietnamese output because the memory quality gate cannot verify "ngày 5 tháng 3" against "March 5".
"""

from __future__ import annotations

import re

from mac_live_translator.templates.model import Slot

_TZ = r"(?:UTC|GMT|PST|PDT|EST|EDT|CST|CDT|MST|MDT|ICT|CET|CEST|JST)|(?:UTC|GMT)[+-](?:0?\d|1[0-4])(?::[0-5]\d)?"
_TIME = re.compile(
    rf"(?:(?P<h12>[1-9]|1[0-2])(?::(?P<m12>[0-5]\d))? ?(?P<ap>AM|PM|am|pm)"
    rf"|(?P<h24>1[3-9]|2[0-3]|00):(?P<m24>[0-5]\d))(?: (?P<tz>{_TZ}))?"
)
_MONTHS = {"January": 31, "February": 29, "March": 31, "April": 30, "May": 31, "June": 30, "July": 31,
           "August": 31, "September": 30, "October": 31, "November": 30, "December": 31}
_WEEKDAYS = frozenset({"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"})
_DATE = re.compile(r"(?P<month>[A-Z][a-z]+) (?P<day>[1-9]\d?)(?P<suf>st|nd|rd|th)?")


def parse_time(text: str) -> Slot | None:
    m = _TIME.fullmatch(text)
    return Slot("time", text, m.groupdict(), text) if m else None


def _suffix(day: int) -> str:
    if 11 <= day % 100 <= 13:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")


def parse_date(text: str) -> Slot | None:
    if text in _WEEKDAYS:
        return Slot("date", text, ("weekday", text), text)
    m = _DATE.fullmatch(text)
    if not m or m["month"] not in _MONTHS:
        return None
    day = int(m["day"])
    if day > _MONTHS[m["month"]] or (m["suf"] is not None and m["suf"] != _suffix(day)):
        return None
    return Slot("date", text, (m["month"], day), text)
