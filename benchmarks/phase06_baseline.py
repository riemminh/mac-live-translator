"""Phase 06 baseline analysis of a replay JSONL (read-only; no inference, no production import).

  python -m benchmarks.phase06_baseline benchmarks/out/replay_<ts>_<id>.jsonl
Prints per-segment latencies and counts. Anything the log cannot show is printed as NOT MEASURED.
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

SPEC_GAP_S = 0.25  # a pause longer than this between speculative partials of one segment = new draft stream


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def pct(xs: list[float], p: float) -> float | None:
    return round(sorted(xs)[min(len(xs) - 1, int(p * len(xs)))], 3) if xs else None


def analyze(rows: list[dict]) -> dict:
    ev = Counter(r["event"] for r in rows)
    start: dict[int, float] = {}
    per: dict[int, dict[str, float]] = defaultdict(dict)
    waits: list[float] = []
    spec_streams: dict[int, list[list[float]]] = defaultdict(list)
    busy = 0.0
    same_text = 0
    last_en: dict[int, str] = {}
    for r in rows:
        d, t, e = r["data"], r["t"], r["event"]
        if e == "english_partial":
            start.setdefault(d["id"], t - d["latency"])
            same_text += last_en.get(d["id"]) == d["text"]
            last_en[d["id"]] = d["text"]
        elif e == "trace":
            s = d["stage"]
            if s == "dequeued":
                waits.append(d["wait"])
            elif s == "translation_done":
                busy += d["request_duration"]
            per[d["id"]].setdefault(s, t)
        elif e == "vietnamese_partial":
            key = "spec" if d.get("is_speculative") else "frag"
            per[d["id"]].setdefault(f"first_{key}_vi", t)
            if key == "spec":
                streams = spec_streams[d["id"]]
                if not streams or t - streams[-1][-1] > SPEC_GAP_S:
                    streams.append([])
                streams[-1].append(t)
    segs = []
    for sid, p in sorted(per.items()):
        s0 = start.get(sid)
        if s0 is None:
            continue
        rel = {k: round(v - s0, 2) for k, v in p.items()}
        segs.append({"id": sid, **{k: rel.get(k) for k in
                     ("first_en_ready", "first_spec_vi", "final_en", "first_frag_vi", "final_vi")}})
    fin = [s["final_vi"] for s in segs if s["final_vi"] is not None]
    t_end = max((r["t"] for r in rows if r["event"] == "vietnamese_final"), default=0.0)
    fe = [s["final_vi"] - s["final_en"] for s in segs if s["final_vi"] and s["final_en"]]
    return {
        "events": dict(ev), "segments": segs,
        "final_latency_s": {"p50": pct(fin, 0.5), "max": max(fin, default=None)},
        "final_en_to_final_vi_s": {"p50": pct(fe, 0.5), "max": round(max(fe, default=0), 2)},
        "fragment_queue_wait_s": {"n": len(waits), "p50": pct(waits, 0.5), "max": max(waits, default=None)},
        "spec_streams_observed": sum(len(v) for v in spec_streams.values()),
        "spec_streams_per_segment": {k: len(v) for k, v in sorted(spec_streams.items())},
        "fragment_requests": ev["ollama_stats"], "fragments_queued": ev["coverage"],
        "reconcile_events": sum(1 for r in rows if r["event"] == "trace" and r["data"]["stage"].startswith("reconciliation")),
        "revision_events": ev["translation_revision"], "cancelled_events": ev["vietnamese_cancelled"],
        "english_partial_repeats": same_text,
        "translator_busy_s": round(busy, 2), "last_final_at_s": round(t_end, 2),
        "NOT_MEASURED": ["speculative started/cancelled/committed counts", "whisper decode count and duration",
                         "effective input text of each LLM request", "scheduler queue age of speculative job"],
    }


def main(argv: list[str]) -> int:
    print(json.dumps(analyze(load(Path(argv[1]))), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
