"""Summarize Phase 05 raw JSONL files: latency tables and side-by-side outputs."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

from benchmarks.fastmodel_core import fmt, pct


def read(path: str) -> list[dict]:
    return [json.loads(ln) for ln in Path(path).read_text().splitlines() if ln.strip()]


def latency_table(rows: list[dict], key=lambda r: "all") -> dict:
    groups: dict = defaultdict(list)
    for r in rows:
        if r.get("type") == "req" and r.get("total_ms") is not None:
            groups[key(r)].append(r["total_ms"])
    return {k: {"n": len(v), "p50": pct(v, 50), "p95": pct(v, 95), "max": max(v)} for k, v in groups.items()}


def main(gemma: str, ct2: str) -> None:
    print("gemma", latency_table(read(gemma)))
    ct = read(ct2)
    cfg = lambda r: (r["intra"], r["beam"], r["prefix"])  # noqa: E731
    for k, v in latency_table(ct, cfg).items():
        print("ct2", k, {a: fmt(b) if isinstance(b, float) or b is None else b for a, b in v.items()})
    for r in ct:
        if r["type"] in ("load", "rss"):
            print(r)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
