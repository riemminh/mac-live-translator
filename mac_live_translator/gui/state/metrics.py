"""Real latency metrics only. A missing value is None and renders 'N/A', never 0."""

from __future__ import annotations

from collections import Counter, deque
from typing import Any

MIN_SAMPLES = 5  # shortcut: fixed minimum for P50/P95; make configurable if the debug drawer needs it
TIERS = ("session_exact", "persistent_exact", "preloaded_exact", "template", "engine")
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
        self.inference: deque[float] = deque(maxlen=max_segments)
        self.runtime: Counter[str] = Counter()
        self.asr_ms: float | None = None
        self.asr_samples: deque[float] = deque(maxlen=max_segments)
        self.peak_rss_mib: float | None = None

    def reset(self) -> None:
        self.onset.clear()
        self.per_seg.clear()
        self.counts.clear()
        self.backlog = self.asr_ms = self.peak_rss_mib = None
        self.inference.clear()
        self.asr_samples.clear()
        self.runtime.clear()

    def telemetry(self, kind: str, d: dict[str, Any]) -> None:
        if kind == "engine_inference":
            self.inference.append(d["seconds"])
            self.runtime["inference"] += 1
            self.runtime["inference:" + d["job"]] += 1
        elif kind == "engine_request_outcome":
            self.runtime["request:" + d["outcome"]] += 1
        elif kind == "memory_lookup":
            self.runtime["lookups"] += 1
            self.runtime["lookup:" + str(d.get("tier") or "miss")] += 1
        elif kind == "memory_commit":
            self.runtime["commits"] += 1
            self.runtime["rejected"] += int(not d["stored"])
        elif kind == "asr_latency":
            self.asr_ms = d["ms"]
            self.asr_samples.append(d["ms"])
        elif kind == "health":
            self.backlog = d.get("translation_backlog", self.backlog)
            self.peak_rss_mib = d.get("peak_rss_mib", self.peak_rss_mib)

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
            self.counts["tier:" + self.source(row["tier"])] += 1
            if row["first_vi_applied"] is None and seg_id in self.onset:
                row["first_vi_applied"] = now - self.onset[seg_id]  # final was the first VI the UI ever applied
        elif kind == "vietnamese_cancelled":
            self.counts["cancelled"] += 1
        elif kind == "translation_incomplete":
            self.counts["incomplete"] += 1
        elif kind == "coverage":
            self.backlog = d.get("queue_size")

    @staticmethod
    def source(tier: str | None) -> str:
        return "engine" if tier == "llm" else tier or "unknown"

    def tier_stats(self) -> dict[str, Any]:
        """Finals per source tier. Engine calls are counted separately at the CT2 batch."""
        tiers = {t: self.counts.get("tier:" + t, 0) for t in TIERS}
        total = sum(self.counts[k] for k in self.counts if k.startswith("tier:"))
        hits = sum(tiers[t] for t in TIERS if t != "engine")
        return {**tiers, "total": total, "hit_rate": hits / total if total else None}

    def snapshot(self) -> dict[str, Any]:
        out: dict[str, Any] = {"backlog": self.backlog, "counts": dict(self.counts), "segments": len(self.per_seg)}
        out["tiers"] = self.tier_stats()
        out.update(runtime=dict(self.runtime), asr_ms=self.asr_ms, peak_rss_mib=self.peak_rss_mib)
        for key, series in (("asr", self.asr_samples), ("translation", self.inference)):
            samples = list(series)
            out[key] = {"n": len(samples), "p50": percentile(samples, 50), "p95": percentile(samples, 95)}
        for name in SERIES:
            vals = [r[name] for r in self.per_seg.values() if r[name] is not None]
            out[name] = {"n": len(vals), "p50": percentile(vals, 50), "p95": percentile(vals, 95)}
        return out
