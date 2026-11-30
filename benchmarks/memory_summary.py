"""Summaries of run_memory rows. Percentiles use common.percentile ('insufficient n' rules)."""

from __future__ import annotations

from benchmarks.common import percentile


def pct(values: list[float], p: float) -> float | str:
    got = percentile(values, p)
    return "insufficient n" if got is None else round(got, 3)


def reqs(rows: list[dict], phase: str) -> list[dict]:
    return [r for r in rows if r.get("type") == "req" and r.get("phase") == phase]


def stats(rows: list[dict], phase: str) -> dict:
    rs = reqs(rows, phase)
    ok = [r for r in rs if r.get("ok")]
    ft = [r["first_token_s"] * 1000 for r in ok if "first_token_s" in r]
    tot = [r["total_s"] * 1000 for r in ok]
    return {"n": len(rs), "failed": len(rs) - len(ok),
            "first_token_ms_p50": pct(ft, 50), "first_token_ms_p95": pct(ft, 95),
            "total_ms_p50": pct(tot, 50), "total_ms_p95": pct(tot, 95),
            "llm_calls": sum(1 for r in rs if r.get("llm_call")),
            "hits": sum(1 for r in ok if r.get("tier", "llm") != "llm" and r.get("llm_call") is False)}


def hit_latency(rows: list[dict], phase: str = "hybrid_p2") -> dict:
    ms = [r["lookup_ms"] for r in reqs(rows, phase) if r.get("ok") and r.get("llm_call") is False]
    return {"n": len(ms), "p50_ms": pct(ms, 50), "p95_ms": pct(ms, 95)}


def summarize(rows: list[dict]) -> dict:
    s: dict = {name: stats(rows, name) for name in sorted({r["phase"] for r in rows if r.get("type") == "req"})}
    p2 = s.get("hybrid_p2", {"n": 0, "hits": 0})
    base = sum(s.get(k, {}).get("llm_calls", 0) for k in ("baseline_p1", "baseline_p2"))
    hyb = sum(s.get(k, {}).get("llm_calls", 0) for k in ("hybrid_p1", "hybrid_p2"))
    s["repeat_hit_rate"] = round(p2["hits"] / p2["n"], 3) if p2["n"] else "NOT RUN"
    s["llm_calls_avoided"] = round(1 - hyb / base, 3) if base else "NOT RUN"
    s["hit_latency"] = hit_latency(rows)
    s["false_hits_unseen"] = (s.get("hybrid_heldout", {}).get("hits", 0) if "hybrid_heldout" in s else "NOT RUN")
    s["false_hits_empty_memory"] = s.get("hybrid_p1", {}).get("hits", "NOT RUN")
    adv = [r for r in rows if r.get("type") == "adv"]
    s["adversarial"] = {"probes": len(adv), "stored": sum(r["stored"] for r in adv),
                        "not_stored_vacuous": sum(not r["stored"] for r in adv),
                        "false_accepted": sum(r["false_hit"] for r in adv)}
    s["persistent"] = persistent_summary(rows)
    return s


def persistent_summary(rows: list[dict]) -> dict:
    ps = [r for r in rows if r.get("type") == "persist"]
    if not any(r.get("kind") == "a_hit" for r in ps):
        return {"status": "NOT RUN" if not ps else "BLOCKED"}
    lat = [r["lookup_ms"] for r in ps if r["kind"] == "a_hit" and r["hit"]]
    count = lambda kind, hit: sum(1 for r in ps if r["kind"] == kind and r["hit"] is hit)  # noqa: E731
    return {"a_lookups": sum(1 for r in ps if r["kind"] == "a_hit"), "a_hits": count("a_hit", True),
            "hit_latency_n": len(lat), "hit_p50_ms": pct(lat, 50), "hit_p95_ms": pct(lat, 95),
            "false_hits_b": count("b_probe", True), "false_hits_heldout": count("heldout_probe", True),
            "reload_wait_ms": next((round(r["ms"], 1) for r in ps if r["kind"] == "reload_wait_ms"), None)}


def exit_status(rows: list[dict]) -> int:
    """1 on any failed request, invalid cold run, false hit, or persistent reload failure."""
    s = summarize(rows)
    bad = any(r.get("type") == "cold_invalid" or (r.get("type") == "req" and not r.get("ok")) for r in rows)
    p = s["persistent"]
    bad = bad or s["adversarial"]["false_accepted"] > 0 or s["false_hits_unseen"] not in (0, "NOT RUN")
    bad = bad or s["false_hits_empty_memory"] not in (0, "NOT RUN")
    bad = bad or p.get("status") == "BLOCKED" or p.get("false_hits_b", 0) > 0 or p.get("false_hits_heldout", 0) > 0
    bad = bad or p.get("a_hits", 0) != p.get("a_lookups", 0)
    return 1 if bad else 0
