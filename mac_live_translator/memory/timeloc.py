"""Fixed English -> Vietnamese mapping for clock times, months and weekdays. No model, no guessing.

Used by the template slot parsers (to render) and by the quality guard (to verify). Numeric values are never
changed: hour, minute and day keep their source digits and order.

AM/PM -> period word (Vietnamese convention):
  12 AM = "đêm" (midnight)     1-11 AM = "sáng"
  12 PM = "trưa" (noon)        1-5 PM = "chiều"     6-11 PM = "tối"
24h times ("15:00") are not localized: they stay as written. Timezones stay verbatim.
"""

from __future__ import annotations

MONTHS: dict[str, tuple[int, int]] = {  # name -> (month number, max day; February allows the 29th)
    "January": (1, 31), "February": (2, 29), "March": (3, 31), "April": (4, 30), "May": (5, 31), "June": (6, 30),
    "July": (7, 31), "August": (8, 31), "September": (9, 30), "October": (10, 31), "November": (11, 30),
    "December": (12, 31)}
WEEKDAYS: dict[str, str] = {"Monday": "thứ Hai", "Tuesday": "thứ Ba", "Wednesday": "thứ Tư", "Thursday": "thứ Năm",
                            "Friday": "thứ Sáu", "Saturday": "thứ Bảy", "Sunday": "Chủ nhật"}


def period_word(hour: int, ap: str) -> str:
    """Vietnamese part of day for a 12h clock hour (1-12) and "AM"/"PM" (any case)."""
    if ap.upper() == "AM":
        return "đêm" if hour == 12 else "sáng"
    return "trưa" if hour == 12 else "chiều" if hour <= 5 else "tối"


def render_time(g: dict[str, str | None]) -> str:
    """g = named groups of the strict time regex. 24h stays verbatim; 12h becomes "H giờ [MM] period [tz]"."""
    tz = f" {g['tz']}" if g.get("tz") else ""
    if g.get("h24"):
        return f"{g['h24']}:{g['m24']}{tz}"
    minute = f" {g['m12']}" if g.get("m12") else ""
    return f"{g['h12']} giờ{minute} {period_word(int(g['h12']), g['ap'])}{tz}"


def render_date(month: str | None, day: int | None, weekday: str | None) -> str:
    parts = [WEEKDAYS[weekday]] if weekday else []
    if month:
        parts.append(f"ngày {day} tháng {MONTHS[month][0]}")
    return ", ".join(parts)
