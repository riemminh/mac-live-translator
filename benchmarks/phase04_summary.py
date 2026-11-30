"""Summaries of run_phase04 rows. Percentiles use common.percentile ('insufficient n')."""

from __future__ import annotations

from benchmarks.memory_summary import pct

GROUPS = ("inpack", "template", "heldout", "adv_preloaded", "adv_template")


def violates(r: dict) -> bool:
    """A template hit whose VI lacks a required slot string or contains a forbidden one."""
    vi = r.get("vi", "")
    return r.get("tier") == "template" and (any(m not in vi for m in r.get("must", [])) or any(f in vi for f in r.get("forbid", [])))


def lookup_summary(rows: list[dict], system: str = "chain") -> dict:
    out: dict = {}
    for g in GROUPS:
        rs = [r for r in rows if r.get("type") == "lookup" and r["system"] == system and r["group"] == g]
        run0 = [r for r in rs if r["run"] == 0]
        hits = [r["lookup_ms"] for r in rs if r["hit"]]
        miss = [r["lookup_ms"] for r in rs if not r["hit"]]
        tiers: dict[str, int] = {}
        for r in run0:
            tiers[r["tier"]] = tiers.get(r["tier"], 0) + 1
        n_hit = sum(r["hit"] for r in run0)
        out[g] = {"n": len(run0), "hits": n_hit, "hit_rate": round(n_hit / len(run0), 3) if run0 else "NOT RUN",
                  "tiers": tiers, "hit_lookup_n": len(hits), "hit_p50_ms": pct(hits, 50), "hit_p95_ms": pct(hits, 95),
                  "miss_lookup_n": len(miss), "miss_p50_ms": pct(miss, 50), "miss_p95_ms": pct(miss, 95)}
    chain0 = [r for r in rows if r.get("type") == "lookup" and r["system"] == "chain" and r["run"] == 0]
    out["template_must_forbid_violations"] = sum(violates(r) for r in chain0)
    out["false_hits_heldout"] = out["heldout"]["hits"]
    out["false_hits_adversarial"] = out["adv_preloaded"]["hits"] + out["adv_template"]["hits"]
    return out


def total_ms(rows: list[dict], phase: str) -> list[float]:
    return [r["total_s"] * 1000 for r in rows if r.get("type") == "req" and r.get("phase") == phase and r.get("ok")]


def llm_summary(rows: list[dict]) -> dict:
    out: dict = {}
    for g in GROUPS:
        b = [r for r in rows if r.get("type") == "req" and r["phase"] == f"baseline_{g}"]
        h = [r for r in rows if r.get("type") == "req" and r["phase"] == f"hybrid_{g}"]
        if not b:
            out[g] = "NOT RUN"
            continue
        out[g] = {"n_requests": len(h), "failed": sum(not r.get("ok") for r in b + h),
                  "baseline_total_p50_ms": pct(total_ms(rows, f"baseline_{g}"), 50),
                  "baseline_total_p95_ms": pct(total_ms(rows, f"baseline_{g}"), 95),
                  "hybrid_total_p50_ms": pct(total_ms(rows, f"hybrid_{g}"), 50),
                  "hybrid_total_p95_ms": pct(total_ms(rows, f"hybrid_{g}"), 95),
                  "baseline_llm_calls": sum(1 for r in b if r.get("llm_call")),
                  "hybrid_llm_calls": sum(1 for r in h if r.get("llm_call"))}
    return out


def calls_avoided(rows: list[dict]) -> dict:
    """LLM calls the chain avoids vs Phase 02 exact-only on the SAME items (run 0, real lookups, empty memory)."""
    r0 = [r for r in rows if r.get("type") == "lookup" and r["run"] == 0]
    n = sum(1 for r in r0 if r["system"] == "exact_only" and not r["hit"])
    c = sum(1 for r in r0 if r["system"] == "chain" and not r["hit"])
    return {"exact_only_llm_calls": n, "chain_llm_calls": c, "avoided_vs_exact_only": round(1 - c / n, 3) if n else "NOT RUN",
            "note": "workload is built to contain template/preloaded-eligible sentences; not a prediction for real meetings"}


def review_list(rows: list[dict]) -> list[dict]:
    """Unique (EN, VI, tier) for every chain hit, plus the LLM baseline VI for comparison when it ran."""
    base = {r["text"]: r.get("vi") for r in rows if r.get("type") == "req" and r["phase"].startswith("baseline_") and r.get("ok")}
    seen: dict[str, dict] = {}
    for r in rows:
        if r.get("type") == "lookup" and r["system"] == "chain" and r["hit"] and r["text"] not in seen:
            seen[r["text"]] = {"en": r["text"], "vi": r["vi"], "tier": r["tier"], "group": r["group"], "llm_vi": base.get(r["text"])}
    return list(seen.values())


def summarize(rows: list[dict]) -> dict:
    return {"lookup": lookup_summary(rows), "llm": llm_summary(rows), "calls": calls_avoided(rows),
            "failed_requests": sum(1 for r in rows if r.get("type") == "req" and not r.get("ok")),
            "hybrid_requests_served_without_llm": sum(
                1 for r in rows if r.get("type") == "req" and r["phase"].startswith("hybrid_") and r.get("llm_call") is False)}


def exit_status(rows: list[dict]) -> int:
    s = lookup_summary(rows)
    bad = s["false_hits_heldout"] or s["false_hits_adversarial"] or s["template_must_forbid_violations"]
    return 1 if bad or any(r.get("type") == "req" and not r.get("ok") for r in rows) else 0
