"""Clock period (AM/PM) and weekday check. Heuristic filter, NOT a proof of correct translation.

Digits and their order are checked by quality_num. This rule checks the words that digits cannot show:
"3 AM" must not become "3 giờ chiều", "Friday" must not become "thứ Hai". Output that keeps the English "3 PM" or
"Friday" verbatim is also accepted when it is the same as the source.
"""

from __future__ import annotations

import re

from mac_live_translator.memory.timeloc import WEEKDAYS, period_word

_CLOCK = re.compile(r"\b(\d{1,2})(?::\d{2})? ?(AM|PM|am|pm)\b")
_PERIOD = re.compile(r"\b(?:sáng|trưa|chiều|tối|đêm)\b")
_EN_DAY = re.compile(rf"\b(?:{'|'.join(WEEKDAYS)})\b")
_ZONE = re.compile(r"\b(?:[PMCE][SD]T|UTC|GMT|CET|BST|IST|JST|ICT)(?:[+-]\d{1,2})?\b")
_DAYPART = re.compile(r"\b(mornings?|afternoons?|evenings?|nights?|noon|tonight|midnight|a\.?m|p\.?m)\b", re.I)
_VI_CLOCK_PERIOD = re.compile(r"\d(?: giờ(?: \d{1,2})?)? (?:sáng|trưa|chiều|tối|đêm)\b|\d ?(?:AM|PM)\b", re.I)
_VI_DAY = re.compile(r"thứ (?:hai|ba|tư|năm|sáu|bảy)\b|chủ nhật", re.I)


def check_time_words(en: str, vi: str) -> str | None:
    clocks = _CLOCK.findall(en)
    if clocks:
        found = _PERIOD.findall(vi.casefold())
        if found:
            if found != [period_word(int(h), ap) for h, ap in clocks]:
                return "time period mismatch"
        elif [ap.upper() for _, ap in _CLOCK.findall(vi)] != [ap.upper() for _, ap in clocks]:
            return "am/pm lost"
    elif _VI_CLOCK_PERIOD.search(vi) and not _DAYPART.search(en):
        return "period invented"  # "3:30" must not become "3:30 chiều" / "3:30 PM"
    for zone in _ZONE.findall(en):
        if zone.casefold() not in vi.casefold():
            return "timezone lost"
    days = _EN_DAY.findall(en)
    if days:
        found_vi = [d.casefold() for d in _VI_DAY.findall(vi)]
        if found_vi:
            if found_vi != [WEEKDAYS[d].casefold() for d in days]:
                return "weekday mismatch"
        elif _EN_DAY.findall(vi) != days:
            return "weekday lost"
    return None
