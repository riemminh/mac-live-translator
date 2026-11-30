"""Summarize a run_text JSONL into Markdown (n, P50/P95; failures counted, not zeroed)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from benchmarks.common import percentile


def fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 1000:.0f} ms"


def summarize(rows: list[dict], phase: str) -> str:
    reqs = [r for r in rows if r.get("type") == "req" and r["phase"] == phase]
    ok = [r for r in reqs if r["ok"]]
    total = [r["total_s"] for r in ok]
    first = [r["first_token_s"] for r in ok if "first_token_s" in r]
    return (f"| {phase} | {len(reqs)} | {len(reqs) - len(ok)} | "
            f"{fmt(percentile(first, 50))} | {fmt(percentile(first, 95))} | "
            f"{fmt(percentile(total, 50))} | {fmt(percentile(total, 95))} |")


def main(path: str) -> None:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]
    meta = rows[0]
    print(f"Model `{meta['model']}`, fixture sha256 `{meta['fixture_sha256'][:12]}`, "
          f"git `{meta['git_head']}`, ts {meta['ts']}\n")
    print("| phase | n | failed | first-token P50 | P95 | total P50 | P95 |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for phase in ("cold_first", "warm"):
        print(summarize(rows, phase))
    mem = [r["ollama_rss_mb"] for r in rows if r.get("ollama_rss_mb") is not None]
    if mem:
        print(f"\nOllama loaded-model size MB (/api/ps): min {min(mem):.0f}, max {max(mem):.0f}, "
              f"samples {len(mem)}. Process RSS: NOT MEASURED.")


if __name__ == "__main__":
    main(sys.argv[1])
