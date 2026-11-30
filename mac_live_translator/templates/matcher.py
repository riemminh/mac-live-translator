"""Strict anchored template matcher. Any doubt returns None so the caller falls back to the LLM."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from mac_live_translator.memory.normalize import normalize
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.templates import slots, slots_time
from mac_live_translator.templates.loader import DEFAULT_FILE, DEFAULT_RANGE, Template, load_templates
from mac_live_translator.templates.model import Slot, TemplateMatch

MAX_TEXT = 200
_PARSERS = {"number": slots.parse_number, "time": slots_time.parse_time, "date": slots_time.parse_date,
            "duration_unit": slots.parse_duration_unit, "data_unit": slots.parse_data_unit, "unit": slots.parse_unit}


@lru_cache(maxsize=4)
def _engine(path: Path) -> tuple[str, dict[str, list[Template]]]:
    return load_templates(path)


def _parse_slots(t: Template, m) -> dict[str, Slot] | None:
    out: dict[str, Slot] = {}
    for name in m.re.groupindex:
        slot = _PARSERS[name](m[name])
        if slot is None:
            return None
        out[name] = Slot(slot.kind, slot.text, slot.value, slot.vi, *m.span(name))
    num = out.get("number")
    if num is not None:
        lo, hi = t.ranges.get("number", DEFAULT_RANGE)
        if not lo <= num.value <= hi:
            return None
    for s in out.values():
        # "1 day" / "2 days": number and plural form must agree, otherwise the text is odd or garbled.
        if s.kind in ("duration_unit", "unit") and isinstance(s.value, tuple) and num is not None:
            if s.value[1] == slots.is_one(num):
                return None
    return out


def match_template(text: str, context: str = "", domains: frozenset[str] | None = None,
                   path: Path = DEFAULT_FILE) -> TemplateMatch | None:
    """Match the FULL text against curated templates. context is unused: templates are context-independent."""
    version, buckets = _engine(Path(path))
    norm = normalize(text).replace("\u2019", "'")
    if not norm or len(norm) > MAX_TEXT:
        return None
    for t in buckets.get(norm.split(" ", 1)[0], ()):
        if domains is not None and t.domain not in domains:
            continue
        m = t.regex.fullmatch(norm)
        parsed = _parse_slots(t, m) if m else None
        if parsed is None:
            continue
        vi = t.vi
        for name, slot in parsed.items():
            vi = vi.replace("{" + name + "}", slot.vi)
        if check_quality(norm, vi) is not None:
            return None
        return TemplateMatch(vi, t.id, version, parsed, t.domain, t.polarity)
    return None
