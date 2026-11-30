"""Objective check of a replay artifact: missing translations and previous-sentence leaks.

Usage: python -m benchmarks.replay_check benchmarks/out/replay_*.jsonl   (exit 1 on any problem)
Per (session, segment id): every english_final needs exactly one non-empty vietnamese_final
that is not earlier than it. Otherwise it is MISSING (with the reason: skipped, incomplete,
empty, no event), DUPLICATE or OUT_OF_ORDER. Leak check (kept): VI/EN word ratio <= MAX_RATIO and
no 4-word run shared with an earlier VI final of the same session and pass.
Unknown event names are ignored; names starting with translation_incomplete/translation_skipped
are counted. Reads the artifact; writes nothing.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from typing import Any

MAX_RATIO = 2.5
GRAM = 4
INCOMPLETE = ("translation_incomplete", "translation_skipped")


def load(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def grams(text: str) -> set[tuple[str, ...]]:
    w = text.lower().replace(".", " ").replace(",", " ").split()
    return {tuple(w[i:i + GRAM]) for i in range(len(w) - GRAM + 1)}


def _pass_of(t: float, starts: list[float]) -> int:
    return sum(1 for s in starts[1:] if t >= s)


def _leak(ratio: float, v: str, earlier: set) -> bool:
    return ratio > MAX_RATIO or bool(grams(v) & earlier)


def analyze(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Return {segments, missing, duplicate, out_of_order, incomplete_events, leaks}."""
    starts = next((r["data"].get("pass_starts") for r in rows if r.get("event") == "meta"
                   and r.get("data", {}).get("pass_starts")), None) or [0.0]
    en, vi, bad = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in rows:
        d, name = r.get("data", {}), r.get("event", "")
        if "id" not in d:
            continue
        key = (d.get("session", 0), d["id"])
        if name == "english_final":
            en[key].append((r.get("t", 0.0), d.get("text") or ""))
        elif name == "vietnamese_final":
            vi[key].append((r.get("t", 0.0), d.get("text") or "", d.get("revision")))
        elif name.startswith(INCOMPLETE):
            bad[key].append(name)
    out: dict[str, Any] = {"segments": [], "missing": [], "duplicate": [], "out_of_order": [],
                           "incomplete_events": sum(len(v) for v in bad.values()), "leaks": []}
    first_vi: dict[tuple, dict] = {}
    for key in sorted(en):
        t_en, text = en[key][0]
        group = (key[0], _pass_of(t_en, starts))
        label = {"session": key[0], "id": key[1], "pass": group[1]}
        if len(en[key]) > 1 or len(vi[key]) > 1:
            out["duplicate"].append(label)
        finals = vi.get(key, [])
        good = [f for f in finals if f[1].strip()]
        if not good:
            reason = ("empty vi" if finals else "skipped/incomplete only" if bad.get(key) else "no vi final")
            out["missing"].append({**label, "reason": reason})
            continue
        t_vi, v, _rev = good[0]
        if t_vi < t_en:
            out["out_of_order"].append(label)
        first_vi[key] = {**label, "vi": v, "en": text}
    for key, s in sorted(first_vi.items()):
        earlier = set().union(*(grams(o["vi"]) for k, o in first_vi.items()
                                if k[0] == key[0] and k[1] < key[1] and o["pass"] == s["pass"]))
        ratio = len(s["vi"].split()) / max(1, len(s["en"].split()))
        words = s["vi"].lower().split()
        out["segments"].append({"session": key[0], "id": key[1], "pass": s["pass"], "ratio": round(ratio, 2),
                                "leak": _leak(ratio, s["vi"], earlier),
                                "repeated_word": any(a == b for a, b in zip(words, words[1:]))})
    out["leaks"] = [(s["session"], s["id"]) for s in out["segments"] if s["leak"]]
    return out


def ok(report: dict[str, Any]) -> bool:
    return not (report["missing"] or report["duplicate"] or report["out_of_order"] or report["leaks"])


def main(paths: list[str]) -> int:
    code = 0
    for path in paths:
        rep = analyze(load(path))
        print(path, "OK" if ok(rep) else "FAIL")
        print(f"  EN finals={len(rep['segments']) + len(rep['missing'])} missing={len(rep['missing'])} "
              f"duplicate={len(rep['duplicate'])} out_of_order={len(rep['out_of_order'])} "
              f"incomplete/skipped events={rep['incomplete_events']} leaks={len(rep['leaks'])}")
        for m in rep["missing"]:
            print("  MISSING", m)
        for name in ("duplicate", "out_of_order"):
            for m in rep[name]:
                print(" ", name.upper(), m)
        for s in rep["segments"]:
            print(" ", s)
        code |= 0 if ok(rep) else 1
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
