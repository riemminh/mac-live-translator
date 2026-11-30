"""Per-segment tier/source and totals for a replay run (hits, LLM calls)."""

from __future__ import annotations

from typing import Any


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    starts = next((r["data"]["pass_starts"] for r in rows if r.get("event") == "meta"
                   and r.get("data", {}).get("pass_starts")), [0.0])
    segs: list[dict[str, Any]] = []
    engine_calls = sum(r.get("event") == "engine_inference" for r in rows)
    historical_calls = 0
    for r in rows:
        d = r.get("data", {})
        if r.get("event") == "ollama_stats":
            historical_calls += 1
        elif r.get("event") == "vietnamese_final":
            tier = d.get("tier", "llm")
            tier = "engine" if tier == "llm" else tier
            segs.append({"id": d.get("id"), "pass": sum(1 for s in starts[1:] if r["t"] >= s),
                         "tier": tier, "source": "engine" if tier == "engine" else "memory"})
    per_pass: dict[int, dict[str, int]] = {}
    for s in segs:
        c = per_pass.setdefault(s["pass"], {"finals": 0, "exact_hits": 0})
        c["finals"] += 1
        c["exact_hits"] += s["source"] == "memory"
    return {"segments": segs, "engine_calls": engine_calls, "per_pass": per_pass,
            **({"llm_calls": historical_calls} if historical_calls else {}),
            "hits": sum(c["exact_hits"] for c in per_pass.values())}
