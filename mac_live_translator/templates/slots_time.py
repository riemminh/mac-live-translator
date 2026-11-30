"""Strict clock-time and date parsers with exact, model-free Vietnamese localization (see memory.timeloc).

Time: "3 PM", "3:30 pm", "3PM" -> "3 giờ chiều", "3 giờ 30 chiều"; 24h "15:00" (hour 13-23 or "00") stays
"15:00". "3:30" / "10:00" without AM/PM is ambiguous (12h vs 24h) and rejected. Optional trailing timezone from a
fixed list, kept verbatim. Date: "March 5", "March 5th" -> "ngày 5 tháng 3" (ordinal suffix must be exact, day must
exist in that month), a weekday name -> "thứ Hai".."Chủ nhật", or "Friday, March 5" -> "thứ Sáu, ngày 5 tháng 3".
Numeric dates ("03/04", "3-4") are ambiguous (dd/mm vs mm/dd) and rejected. Years in dates are not supported.
Digits (hour, minute, day, month) keep their source values and order; the quality guard verifies this.
"""


from __future__ import annotations

import re

from mac_live_translator.memory.timeloc import MONTHS, WEEKDAYS, render_date, render_time
from mac_live_translator.templates.model import Slot

_TZ = r"(?:UTC|GMT|PST|PDT|EST|EDT|CST|CDT|MST|MDT|ICT|CET|CEST|JST)|(?:UTC|GMT)[+-](?:0?\d|1[0-4])(?::[0-5]\d)?"
_TIME = re.compile(
    rf"(?:(?P<h12>[1-9]|1[0-2])(?::(?P<m12>[0-5]\d))? ?(?P<ap>AM|PM|am|pm)"
    rf"|(?P<h24>1[3-9]|2[0-3]|00):(?P<m24>[0-5]\d))(?: (?P<tz>{_TZ}))?"
)
_DATE = re.compile(r"(?:(?P<wd>[A-Z][a-z]+), )?(?P<month>[A-Z][a-z]+) (?P<day>[1-9]\d?)(?P<suf>st|nd|rd|th)?")


def parse_time(text: str) -> Slot | None:
    m = _TIME.fullmatch(text)
    return Slot("time", text, m.groupdict(), render_time(m.groupdict())) if m else None


def _suffix(day: int) -> str:
    if 11 <= day % 100 <= 13:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")


def parse_date(text: str) -> Slot | None:
    if text in WEEKDAYS:
        return Slot("date", text, ("weekday", text), render_date(None, None, text))
    m = _DATE.fullmatch(text)
    if not m or m["month"] not in MONTHS or (m["wd"] is not None and m["wd"] not in WEEKDAYS):
        return None
    day = int(m["day"])
    if day > MONTHS[m["month"]][1] or (m["suf"] is not None and m["suf"] != _suffix(day)):
        return None
    value = (m["month"], day) if m["wd"] is None else (m["wd"], m["month"], day)
    return Slot("date", text, value, render_date(m["month"], day, m["wd"]))
