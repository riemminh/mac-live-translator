"""Person (I/you/we/they/he/she) reversal check. Heuristic filter, NOT a proof of correct translation.

Only unambiguous Vietnamese pronouns are used. "anh/chị/em/ông/bà/mình" can mean I or you, so they are ignored.
"""

from __future__ import annotations

import re

_EN = re.compile(
    r"\b(?:(?P<i>me|my|mine|myself)|(?P<we>we|our|ours|ourselves|let's)|(?P<you>you|your|yours|yourself)|"
    r"(?P<they>they|them|their|theirs)|(?P<he>he|him|his|himself)|(?P<she>she|her|hers|herself))\b",
    re.I,
)
_EN_CASE = re.compile(r"\b(?:(?P<i>I)|(?P<we>[Uu]s))\b")  # "I" and "us" only in these spellings (not "US")
_VI = re.compile(
    r"(?<!\w)(?:(?P<we>chúng tôi|chúng ta|chúng mình|bọn tôi|tụi tôi)|"
    r"(?P<i>tôi)|"
    r"(?P<you>các bạn|quý vị|bạn|ngài)|"
    r"(?P<they>bọn họ|họ|chúng nó|chúng)|"
    r"(?P<he>anh ấy|ông ấy|anh ta|ông ta|cậu ấy|hắn|ổng)|"
    r"(?P<she>cô ấy|chị ấy|bà ấy|cô ta|bà ta|chị ta|bả))(?!\w)"
)
_COMPAT = {"i": {"i", "we"}, "we": {"we"}, "you": {"you"}, "they": {"they"}, "he": {"he"}, "she": {"she"}}


def _en_roles(en: str) -> list[str]:
    found = [(m.start(), m.lastgroup) for rx in (_EN, _EN_CASE) for m in rx.finditer(en)]
    return list(dict.fromkeys(role for _, role in sorted(found)))


def check_person(en: str, vi: str) -> str | None:
    """Reject a pair whose clearly marked Vietnamese persons do not match the English ones, or swap their order."""
    en_roles = _en_roles(en)
    if not en_roles:
        return None
    vi_roles = [m.lastgroup for m in _VI.finditer(vi.casefold())]
    if any(not (_COMPAT[r] & set(en_roles)) for r in vi_roles):
        return "person mismatch"
    if len(en_roles) >= 2:
        def pos(role: str) -> int | None:
            return next((i for i, r in enumerate(vi_roles) if role in _COMPAT[r]), None)
        a, b = pos(en_roles[0]), pos(en_roles[1])
        if a is not None and b is not None and a > b:
            return "person order"
    return None
