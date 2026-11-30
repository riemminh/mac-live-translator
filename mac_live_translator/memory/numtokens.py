"""ONE definition of a "number token", shared by the template slot parsers and the quality guard (quality_num).

Source-text (EN) number tokens, in text order:
- digit groups "12", "3.5", "1,000", "1.000", "2024". The guard keeps the text verbatim ("1,000" != "1000").
  Ordinals ("3rd"), percents ("50%") and ranges ("3-5") are just their digit groups: [3], [50], [3, 5].
- number words two..ninety-nine ("two", "twenty", "twenty-five"), any case, read as their digits.
  "zero" and "one" are NOT number words: "one" is mostly a pronoun ("which one?"). Parser and guard both ignore them,
  so the parser never accepts "one day" (it falls back to the LLM).
- "Month D" ("March 5th") gives [D, month number], the order of the Vietnamese "ngày D tháng M".
Vietnamese (VI) tokens: digit groups and the words hai..mười. "năm" is also "year" and "thứ <word>" is a weekday,
so "năm" right after a number and any word after "thứ" are not numbers. "phần trăm" is "percent", not a number.

The template parser accepts only a strict subset of what the guard reads (plain integers up to 9 digits, decimals
with 1-2 fraction digits, lowercase number words, compounds with "-"). Everything the parser accepts is read by the
guard with the same value.
"""

from __future__ import annotations

import re

from mac_live_translator.memory.timeloc import MONTHS

MAX_DIGITS = 9
INT = re.compile(rf"(?:0|[1-9]\d{{0,{MAX_DIGITS - 1}}})")
DEC = re.compile(rf"(?:0|[1-9]\d{{0,{MAX_DIGITS - 1}}})\.\d{{1,2}}")
_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
         "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]
_TENS = {"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
WORD_VALUES: dict[str, int] = {w: i for i, w in enumerate(_ONES) if i >= 2}
WORD_VALUES.update(_TENS)
for _t, _v in [("twenty", 20), *_TENS.items()]:
    for _o in range(1, 10):
        WORD_VALUES[f"{_t}-{_ONES[_o]}"] = _v + _o

_WORDS_RE = "|".join(sorted(WORD_VALUES, key=len, reverse=True))
_EN = re.compile(
    rf"(?P<mon>{'|'.join(MONTHS)}) (?P<day>\d{{1,2}})(?:st|nd|rd|th)?\b|(?P<num>\d+(?:[.,]\d+)*)"
    rf"|(?i:\b(?P<word>{_WORDS_RE})\b)")
_VI = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+")
_VI_WORDS = {"hai": "2", "ba": "3", "bốn": "4", "năm": "5", "sáu": "6", "bảy": "7", "tám": "8", "chín": "9",
             "mười": "10"}
_YEAR_NEIGHBOURS = {"mỗi", "hàng", "cả", "nhiều", "những", "vài", "trong", "cuối", "đầu", "hồi", "ngoái", "nay",
                    "sau", "trước", "tới", "qua", "ấy", "đó", "mới", "học", "tài"}
PERCENT_VI = re.compile(r"phần trăm", re.I)


def en_values(text: str) -> list[str]:
    out: list[str] = []
    for m in _EN.finditer(text):
        if m["mon"]:
            out += [m["day"], str(MONTHS[m["mon"]][0])]
        elif m["num"]:
            out.append(m["num"])
        else:
            out.append(str(WORD_VALUES[m["word"].casefold()]))
    return out


def vi_values(text: str) -> list[str]:
    toks = _VI.findall(PERCENT_VI.sub("%", text).casefold())
    out: list[str] = []
    for i, t in enumerate(toks):
        prev = toks[i - 1] if i else ""
        if t[0].isdigit():
            out.append(t)
        elif t in _VI_WORDS and prev != "thứ":
            nxt = toks[i + 1] if i + 1 < len(toks) else ""
            if t == "năm" and (prev[:1].isdigit() or prev in _VI_WORDS or {prev, nxt} & _YEAR_NEIGHBOURS):
                continue  # "5 năm" / "mỗi năm" = year
            out.append(_VI_WORDS[t])
    return out
