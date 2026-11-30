"""Load versioned, read-only curated phrase packs. No write path, no network.

Mapping onto memory levels (for the T3 integrator): a preloaded pair is stored as GUARD_CHECKED (rank 2) with
scope "*" (CURATED_SCOPE), origin "preloaded". It never replaces USER_VERIFIED (rank 3, `entry.replaces`), and a
user_verified correction replaces it. Lookup is exact on normalize(): case and punctuation are kept, so
"Thank you." hits and "Thank you!" misses (falls through to the LLM; no punctuation folding by design).
"""

from __future__ import annotations

import json
import threading
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from mac_live_translator.memory.entry import GUARD_CHECKED, POLICY_VERSION, Entry, Key
from mac_live_translator.memory.normalize import CURATED_SCOPE, normalize
from mac_live_translator.preloaded.schema import PackEntry, PreloadedError, validate_pack

DATA_DIR = Path(__file__).parent / "data"
FORMAT = "preloaded-v1"
PreloadedEntry = PackEntry


@dataclass(frozen=True)
class PreloadedHit:
    vi: str
    domain: str
    pack_version: int


@dataclass(frozen=True)
class PreloadedSet:
    version: str  # deterministic; use it in the cache policy namespace
    entries: tuple[PackEntry, ...]
    domains: tuple[str, ...]
    duplicates: tuple[str, ...]  # identical repeats that were dropped (reported, not an error)
    _index: dict[str, PackEntry]
    _hits: Counter[str] = field(default_factory=Counter, compare=False, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, compare=False, repr=False)

    def lookup(self, text: str) -> PreloadedHit | None:
        hit = self._index.get(normalize(text))
        if hit is None:
            return None
        with self._lock:
            self._hits[hit.en] += 1
        return PreloadedHit(hit.vi, hit.domain, hit.pack_version)

    def hit_counts(self) -> dict[str, int]:
        with self._lock:
            return dict(self._hits)

    @staticmethod
    def to_entry(e: PackEntry, model: str, policy: int = POLICY_VERSION) -> Entry:
        """Entry for the memory engine: curated scope, guard_checked level, never above user_verified."""
        key = Key("en", "vi", e.en, "full", CURATED_SCOPE, policy, model)
        return Entry(key, e.vi, level=GUARD_CHECKED, origin="preloaded")


def _read(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PreloadedError(f"{path.name}: cannot read pack: {exc}") from exc


def load_preloaded(domains: frozenset[str] | None = None, data_dir: Path | None = None) -> PreloadedSet:
    """Load enabled domains (None = every pack found). A disabled domain contributes nothing, not even validation."""
    root = data_dir or DATA_DIR
    files = {p.stem: p for p in sorted(root.glob("*.json"))}
    wanted = sorted(files) if domains is None else sorted(domains)
    unknown = [d for d in wanted if d not in files]
    if unknown:
        raise PreloadedError(f"unknown domain(s): {', '.join(unknown)}")
    index: dict[str, PackEntry] = {}
    dups: list[str] = []
    versions: list[str] = []
    for name in wanted:
        domain, version, entries = validate_pack(_read(files[name]), files[name].name)
        if domain != name:
            raise PreloadedError(f"{files[name].name}: domain {domain!r} does not match file name")
        versions.append(f"{domain}={version}")
        for e in entries:
            old = index.get(e.en)
            if old is None:
                index[e.en] = e
            elif old.vi != e.vi:
                raise PreloadedError(f"conflicting duplicate {e.en!r}: {old.domain} vs {e.domain} give different vi")
            else:
                dups.append(f"{e.en!r} in {old.domain} and {e.domain}")
    version_str = f"{FORMAT}:" + (",".join(versions) if versions else "none")
    return PreloadedSet(version_str, tuple(index.values()), tuple(wanted), tuple(dups), index)
