"""Join raw outputs + manual review, apply decision rules, print tables (markdown)."""

from __future__ import annotations

import glob
import json
import statistics as st
import sys
from collections import Counter
from pathlib import Path

from benchmarks.fastmodel_core import evaluate, fmt, pct, verdict
from benchmarks.fastmodel_summary import read

FIX = Path(__file__).resolve().parent / "fixtures"
OUT = Path(__file__).resolve().parent / "out"


def latest(prefix: str) -> str:
    return sorted(glob.glob(str(OUT / f"{prefix}_2*.jsonl")))[-1]


def main(cfg: tuple = (2, 4, 0)) -> list[dict]:
    from mac_live_translator.memory.quality import check_quality
    sents = json.loads((FIX / "fastmodel_set.json").read_text())["sentences"]
    rev = json.loads((FIX / "fastmodel_review.json").read_text())["rows"]
    g = {r["idx"]: r for r in read(latest("fastmodel_gemma")) if r["type"] == "req"}
    ct = [r for r in read(latest("fastmodel_ct2")) if r["type"] == "req"
          and (r["intra"], r["beam"], r["prefix"]) == cfg]
    c = {r["idx"]: r for r in ct}
    print("| # | cats | EN | TranslateGemma VI | OPUS-MT VI | G flags | C flags | G adq/flu | C adq/flu | cq G/C | note |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    gk, ck = Counter(), Counter()
    rej_g = rej_c = 0
    for s in sents:
        i, v = s["id"], rev[str(s["id"])]
        qg, qc = check_quality(s["en"], g[i]["vi"]), check_quality(s["en"], c[i]["vi"])
        rej_g += qg is not None
        rej_c += qc is not None
        gk.update(v["g_flags"])
        ck.update(v["c_flags"])
        print(f"| {i} | {','.join(s['cats'])} | {s['en']} | {g[i]['vi']} | {c[i]['vi']} | {','.join(v['g_flags']) or '-'} "
              f"| {','.join(v['c_flags']) or '-'} | {v['g_adq']}/{v['g_flu']} | {v['c_adq']}/{v['c_flu']} "
              f"| {qg or 'ok'} / {qc or 'ok'} | {v['note']} |")
    ga = st.mean(v["g_adq"] for v in rev.values())
    ca = st.mean(v["c_adq"] for v in rev.values())
    gp = pct([r["total_ms"] for r in g.values()], 50)
    cp = pct([r["total_ms"] for r in c.values()], 50)
    w = {}
    for r in read(latest("fastmodel_whisper")):
        if r["type"] == "whisper":
            w.setdefault(r["cond"], []).append(r["decode_ms"])
    p = {k: st.median(v) for k, v in w.items()}
    rss = [r["peak_rss_mb"] for r in read(latest("fastmodel_ct2loop")) if r["type"] == "rss"][0]
    rules = evaluate(dict(gk), dict(ck), ga, ca, gp, cp, p.get("alone"), p.get("with_ct2"), p.get("with_gemma"), rss)
    print(f"\ncheck_quality rejected: gemma {rej_g}/25, ct2 {rej_c}/25 (signal only)")
    print(f"gemma P50 {fmt(gp)} ms, ct2 P50 {fmt(cp)} ms, whisper P50 {p}")
    print("\n| Rule | Result | Numbers |\n|---|---|---|")
    for r in rules:
        print(f"| {r['rule']} | {'PASS' if r['pass'] else 'FAIL'} | {r['value']} |")
    print(f"\n**{verdict(rules)}**")
    return rules


if __name__ == "__main__":
    main()
