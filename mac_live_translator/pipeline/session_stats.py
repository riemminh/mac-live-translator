"""Per-session counters reported in the closing session_end record."""

from __future__ import annotations

from collections import Counter
from typing import Any


class SessionStats:
    """Lightweight per-session counters for session_end; missing metrics stay None."""

    def __init__(self) -> None:
        self.segments: set[Any] = set()
        self.english_finals = self.vietnamese_finals = self.incomplete = self.cancelled = 0
        self.stale_discarded = self.asr_decodes = self.commits_stored = self.commits_rejected = 0
        self.engine_calls: Counter[str] = Counter()
        self.lookups: Counter[str] = Counter()
        self.peak_rss_mib: float | None = None

    def observe(self, kind: str, data: dict[str, Any]) -> None:
        sid = data.get("id")
        if kind in ("english_final", "vietnamese_final") and sid is not None:
            self.segments.add(sid)
        if kind == "english_final":
            self.english_finals += 1
        elif kind == "vietnamese_final":
            self.vietnamese_finals += 1
        elif kind in ("translation_incomplete", "translation_skipped"):
            self.incomplete += 1
        elif kind == "vietnamese_cancelled":
            self.cancelled += 1
        elif kind == "asr_latency":
            self.asr_decodes += 1
        elif kind == "engine_inference":
            self.engine_calls[str(data.get("job") or "unknown")] += 1
        elif kind == "memory_lookup":
            self.lookups[str(data.get("tier") or "miss")] += 1
        elif kind == "memory_commit":
            self.commits_stored += int(bool(data.get("stored")))
            self.commits_rejected += int(not data.get("stored"))
        elif kind == "trace" and data.get("stage") == "stale_discarded":
            self.stale_discarded += 1
        elif kind == "health" and isinstance(data.get("peak_rss_mib"), (int, float)):
            rss = float(data["peak_rss_mib"])
            self.peak_rss_mib = rss if self.peak_rss_mib is None else max(self.peak_rss_mib, rss)

    def summary(self, **meta: Any) -> dict[str, Any]:
        return {
            **meta, "segments_seen": len(self.segments), "english_finals": self.english_finals,
            "vietnamese_finals": self.vietnamese_finals, "incomplete_count": self.incomplete,
            "cancelled_count": self.cancelled, "stale_discarded_count": self.stale_discarded,
            "asr_decodes": self.asr_decodes, "engine_calls_total": sum(self.engine_calls.values()),
            "engine_calls_by_job": dict(self.engine_calls), "memory_lookups": dict(self.lookups),
            "memory_commits_stored": self.commits_stored, "memory_commits_rejected": self.commits_rejected,
        }
