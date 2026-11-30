"""Load, validate and compile the versioned template data. Malformed data raises TemplateDataError."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from mac_live_translator.templates.model import TemplateDataError

DATA_DIR = Path(__file__).parent / "data"
DEFAULT_FILE = DATA_DIR / "templates_v1.json"
SCHEMA_VERSION = 1
DOMAINS = frozenset({"daily", "interview", "workplace", "software"})
POLARITIES = frozenset({"affirmative", "negative", "question"})
# Loose capture per slot type; the strict parser decides afterwards.
SLOT_RE = {"number": r"[A-Za-z0-9.,-]+", "time": r"[A-Za-z0-9: +-]+?", "date": r"[A-Za-z0-9 ,]+?",
           "duration_unit": r"[A-Za-z]+", "data_unit": r"[A-Za-z]+", "unit": r"[A-Za-z]+"}
DEFAULT_RANGE = (0, 100000)
_SLOT = re.compile(r"\{(\w+)\}")
_NEG = re.compile(r"\b(not|never|no)\b|n't\b", re.I)


@dataclass(frozen=True)
class Template:
    id: str
    domain: str
    polarity: str
    en: str
    vi: str
    regex: re.Pattern[str]
    first: str
    ranges: dict[str, tuple[float, float]]


def _slots(pattern: str) -> list[str]:
    return _SLOT.findall(pattern)


def _compile(en: str) -> re.Pattern[str]:
    out = []
    for i, part in enumerate(_SLOT.split(en)):
        out.append(re.escape(part) if i % 2 == 0 else f"(?P<{part}>{SLOT_RE[part]})")
    return re.compile("".join(out))


def _build(raw: object, seen: set[str]) -> Template:
    if not isinstance(raw, dict):
        raise TemplateDataError("template entry must be an object")
    tid = raw.get("id")
    if not isinstance(tid, str) or not tid:
        raise TemplateDataError("template without id")
    if tid in seen:
        raise TemplateDataError(f"duplicate template id: {tid}")
    seen.add(tid)
    fail = lambda why: TemplateDataError(f"{tid}: {why}")  # noqa: E731
    en, vi = raw.get("en"), raw.get("vi")
    if not isinstance(en, str) or not isinstance(vi, str) or not en or not vi:
        raise fail("en and vi must be non-empty strings")
    if raw.get("domain") not in DOMAINS:
        raise fail(f"unknown domain {raw.get('domain')!r}")
    pol = raw.get("polarity")
    if pol not in POLARITIES:
        raise fail(f"missing or unknown polarity {pol!r}")
    names = _slots(en)
    if not names or len(set(names)) != len(names) or any(n not in SLOT_RE for n in names):
        raise fail("en needs 1+ distinct slots of known types")
    if set(names) != set(_slots(vi)) or len(_slots(vi)) != len(names):
        raise fail("en and vi slot sets differ")
    if en.startswith("{") or en[-1] not in ".?" or (en[-1] == "?") != (pol == "question"):
        raise fail("en must start with a word, end with '.' or '?' ('?' only for questions)")
    if bool(_NEG.search(en)) != (pol == "negative"):
        raise fail("polarity does not match negation in en")
    ranges = {}
    for name, rng in (raw.get("ranges") or {}).items():
        if name not in names or not (isinstance(rng, list) and len(rng) == 2 and rng[0] <= rng[1]):
            raise fail(f"bad range for {name}")
        ranges[name] = (rng[0], rng[1])
    return Template(tid, raw["domain"], pol, en, vi, _compile(en), en.split(" ", 1)[0], ranges)


def load_templates(path: Path = DEFAULT_FILE) -> tuple[str, dict[str, list[Template]]]:
    """Return (template_set_version, templates bucketed by first token)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise TemplateDataError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise TemplateDataError(f"unsupported schema_version, expected {SCHEMA_VERSION}")
    version = data.get("template_set_version")
    if not isinstance(version, str) or not version:
        raise TemplateDataError("missing template_set_version")
    items = data.get("templates")
    if not isinstance(items, list) or not items:
        raise TemplateDataError("templates must be a non-empty list")
    seen: set[str] = set()
    buckets: dict[str, list[Template]] = {}
    for raw in items:
        t = _build(raw, seen)
        buckets.setdefault(t.first, []).append(t)
    return version, buckets
