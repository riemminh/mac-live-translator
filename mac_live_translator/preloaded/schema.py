"""Validation of one preloaded pack. Raises PreloadedError with the file, index and reason."""

from __future__ import annotations

import re
from dataclasses import dataclass

from mac_live_translator.memory.normalize import normalize
from mac_live_translator.memory.quality import check_quality

SCHEMA_VERSION = 1
PROVENANCE = "curated"
_NUM_WORDS = (
    "zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|teen|twenty|thirty|forty|fifty|sixty|"
    "hundred|thousand|million|billion|half|quarter|dozen|noon|midnight|o'clock|"
    "monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|may|june|july|"
    "august|september|october|november|december"
)
_NUMERIC = re.compile(rf"\d|\b(?i:{_NUM_WORDS})\b|\b(?:AM|PM|a\.m\.|p\.m\.)(?!\w)")  # "may" is rejected too: ambiguous modal vs month
_AFFIRM = frozenset({"yes", "no", "okay", "ok", "yeah", "right", "sure", "so", "exactly"})
_WORD = re.compile(r"[\w']+")


class PreloadedError(ValueError):
    """A pack is malformed or unsafe. The message names the pack and entry."""


@dataclass(frozen=True)
class PackEntry:
    en: str  # normalized key text
    vi: str
    domain: str
    pack_version: int


def _fail(where: str, msg: str) -> PreloadedError:
    return PreloadedError(f"{where}: {msg}")


def validate_pack(data: object, name: str) -> tuple[str, int, list[PackEntry]]:
    """Return (domain, pack_version, entries) or raise."""
    if not isinstance(data, dict):
        raise _fail(name, "pack must be a JSON object")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise _fail(name, f"schema_version must be {SCHEMA_VERSION}")
    version, domain, items = data.get("pack_version"), data.get("domain"), data.get("entries")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise _fail(name, "pack_version must be a positive integer")
    if not isinstance(domain, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", domain):
        raise _fail(name, "domain must be a lowercase identifier")
    if not isinstance(items, list) or not items:
        raise _fail(name, "entries must be a non-empty list")
    return domain, version, [_entry(i, item, name, domain, version) for i, item in enumerate(items)]


def _entry(i: int, item: object, name: str, domain: str, version: int) -> PackEntry:
    where = f"{name} entry {i}"
    if not isinstance(item, dict):
        raise _fail(where, "entry must be an object")
    en, vi = item.get("en"), item.get("vi")
    if not isinstance(en, str) or not isinstance(vi, str):
        raise _fail(where, "en and vi must be strings")
    en, vi = normalize(en), normalize(vi)
    if not en or not vi:
        raise _fail(where, "en and vi must not be empty")
    if item.get("provenance") != PROVENANCE:
        raise _fail(where, f"provenance must be {PROVENANCE!r}")
    if not item.get("source"):
        raise _fail(where, "source is required")
    if item.get("context_independent") is not True:
        raise _fail(where, "context_independent must be true")
    if _NUMERIC.search(en) or re.search(r"\d", vi):
        raise _fail(where, f"number/date/time sentences belong to templates: {en!r}")
    words = _WORD.findall(en.casefold())
    if words and (words[0] in _AFFIRM or " ".join(words) in _AFFIRM):
        raise _fail(where, f"context-dependent reply is not allowed: {en!r}")
    reason = check_quality(en, vi)
    if reason:
        raise _fail(where, f"quality gate rejected {en!r}: {reason}")
    return PackEntry(en=en, vi=vi, domain=domain, pack_version=version)
