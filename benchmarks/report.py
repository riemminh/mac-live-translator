"""Summarize a run_text JSONL into Markdown (n, P50/P95; failures counted, not zeroed)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from benchmarks.common import MIN_N_P95, percentile


def fmt(value: float | None) -> str:
    return "insufficient n" if value is None else f"{value * 1000:.0f} ms"


def summarize(rows: list[dict], phase: str) -> str:
    # "cold_first" is the phase name used by the first-generation runner.
    names = ("cold", "cold_first") if phase == "cold" else (phase,)
    reqs = [r for r in rows if r.get("type") == "req" and r["phase"] in names]
    ok = [r for r in reqs if r["ok"]]
    total = [r["total_s"] for r in ok]
    first = [r["first_token_s"] for r in ok if "first_token_s" in r]
    return (f"| {phase} | {len(reqs)} | {len(reqs) - len(ok)} | "
            f"{fmt(percentile(first, 50))} | {fmt(percentile(first, 95))} | "
            f"{fmt(percentile(total, 50))} | {fmt(percentile(total, 95))} |")


def render(rows: list[dict]) -> str:
    meta = rows[0]
    invalid = [r for r in rows if r.get("type") == "cold_invalid"]
    out = [f"Model `{meta['model']}`, run `{meta.get('run_id', 'n/a')}`, "
           f"fixture sha256 `{meta['fixture_sha256'][:12]}`, git `{meta['git_head']}`, "
           f"ts {meta['ts']}\n",
           "| phase | n | failed | first-token P50 | P95 | total P50 | P95 |",
           "|---|---:|---:|---:|---:|---:|---:|",
           summarize(rows, "cold"), summarize(rows, "warm"),
           f"\nPercentiles need n>=3 (P50) / n>={MIN_N_P95} (P95); smaller samples are "
           f"shown as 'insufficient n'. Invalid cold runs (unload not verified): {len(invalid)}."]
    for r in invalid:
        out.append(f"- cold run {r['run']} INVALID: {r['reason']}")
    mem = [r.get("loaded_model_mem_mb", r.get("ollama_rss_mb")) for r in rows]
    mem = [m for m in mem if m is not None]
    if mem:  # old artifacts used the key ollama_rss_mb for the same /api/ps value
        out.append(f"\nLoaded-model size MB (/api/ps, not RSS): min {min(mem):.0f}, "
                   f"max {max(mem):.0f}, samples {len(mem)}. Process RSS: NOT MEASURED.")
    return "\n".join(out)


def main(path: str) -> None:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]
    print(render(rows))


if __name__ == "__main__":
    main(sys.argv[1])
