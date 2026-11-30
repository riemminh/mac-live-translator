"""Real latency metrics only. A missing value is None and renders 'N/A', never 0."""

from __future__ import annotations

from collections import Counter
from typing import Any

MIN_SAMPLES = 5  # shortcut: fixed minimum for P50/P95; make configurable if the debug drawer needs it
TIERS = ("session_exact", "persistent_exact", "preloaded_exact", "template", "llm")
SERIES = ("first_en", "first_vi_applied", "first_vi_received", "final")


def percentile(values: list[float], pct: float, min_samples: int = MIN_SAMPLES) -> float | None:
    """Linear-interpolated percentile; None when there are too few samples."""
    if len(values) < min_samples:
        return None
    xs = sorted(values)
    pos = (len(xs) - 1) * pct / 100
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def fmt_seconds(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.2f}s"


class MetricsModel:
    """Per-segment tier and latencies (seconds). 'first_vi_applied' = onset to the moment the UI state applied the first VI."""

    def __init__(self, max_segments: int = 500) -> None:
        self.max_segments = max_segments
        self.onset: dict[int, float] = {}
        self.per_seg: dict[int, dict[str, Any]] = {}
        self.counts: Counter[str] = Counter()
        self.backlog: int | None = None

    def reset(self) -> None:
        self.onset.clear()
        self.per_seg.clear()
        self.counts.clear()
        self.backlog = None

    def _row(self, seg_id: int) -> dict[str, Any]:
        if seg_id not in self.per_seg and len(self.per_seg) >= self.max_segments:
            oldest = min(self.per_seg)
            del self.per_seg[oldest]
            self.onset.pop(oldest, None)
        return self.per_seg.setdefault(seg_id, {"tier": None, **{k: None for k in SERIES}})

    def note_onset(self, seg_id: int, clock_now: float, latency: float | None = None, source_start: float | None = None) -> None:
        """Speech onset in the UI clock: exact `source_start` (trace event) or now minus the event latency."""
        if source_start is not None:
            self.onset[seg_id] = source_start
        elif latency is not None and seg_id not in self.onset:
            self.onset[seg_id] = clock_now - latency

    def record(self, kind: str, seg_id: int, now: float, d: dict[str, Any]) -> None:
        row = self._row(seg_id)
        if kind == "english_partial" and row["first_en"] is None:
            row["first_en"] = d.get("latency")
        elif kind == "vietnamese_partial" and row["first_vi_applied"] is None and seg_id in self.onset:
            row["first_vi_applied"] = now - self.onset[seg_id]
        elif kind == "vietnamese_final":
            row["final"] = d.get("latency")
            row["first_vi_received"] = d.get("first_token_received_latency")
            row["tier"] = d.get("tier")
            self.counts["tier:" + str(d.get("tier") or "unknown")] += 1
            if row["first_vi_applied"] is None and seg_id in self.onset:
                row["first_vi_applied"] = now - self.onset[seg_id]  # final was the first VI the UI ever applied
        elif kind == "vietnamese_cancelled":
            self.counts["cancelled"] += 1
        elif kind == "translation_incomplete":
            self.counts["incomplete"] += 1
        elif kind == "coverage":
            self.backlog = d.get("queue_size")

    def tier_stats(self) -> dict[str, Any]:
        """Finals per source tier, LLM calls and hit rate over all finals. hit_rate is None (N/A) with no finals."""
        tiers = {t: self.counts.get("tier:" + t, 0) for t in TIERS}
        total = sum(self.counts[k] for k in self.counts if k.startswith("tier:"))
        llm = tiers["llm"] + self.counts.get("tier:unknown", 0)  # a final with no tier label counts as an LLM call
        return {**tiers, "total": total, "llm_calls": llm, "hit_rate": (total - llm) / total if total else None}

    def snapshot(self) -> dict[str, Any]:
        out: dict[str, Any] = {"backlog": self.backlog, "counts": dict(self.counts), "segments": len(self.per_seg)}
        out["tiers"] = self.tier_stats()
        for name in SERIES:
            vals = [r[name] for r in self.per_seg.values() if r[name] is not None]
            out[name] = {"n": len(vals), "p50": percentile(vals, 50), "p95": percentile(vals, 95)}
        return out
