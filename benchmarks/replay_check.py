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


def _check_passes(
    en_by_pass: dict[int, int],
    vi_by_pass: dict[int, int],
    expected_passes: int,
    expected_per_pass: int | None,
) -> list[str]:
    errors: list[str] = []
    target = expected_per_pass if expected_per_pass is not None else (en_by_pass.get(0, 0) if expected_passes > 1 else None)
    for p in range(expected_passes):
        en_c, vi_c = en_by_pass.get(p, 0), vi_by_pass.get(p, 0)
        if en_c == 0:
            errors.append(f"pass {p}: 0 EN finals")
        elif target is not None and en_c != target:
            errors.append(f"pass {p}: EN finals {en_c} != expected {target}")
        if vi_c != en_c:
            errors.append(f"pass {p}: VI finals {vi_c} != EN finals {en_c}")
    extra = sorted(p for p in en_by_pass if p >= expected_passes)
    if extra:
        errors.append(f"unexpected passes {extra}")
    return errors


def analyze(rows: list[dict[str, Any]], expected_per_pass: int | None = None) -> dict[str, Any]:
    """Return {segments, missing, duplicate, out_of_order, incomplete_events, leaks, ended, end_errors, pass_errors}."""
    meta = next((r.get("data", {}) for r in rows if r.get("event") == "meta"), {})
    starts = meta.get("pass_starts") or [0.0]
    expected_passes = int(meta.get("passes") or len(starts) or 1)
    en, vi, bad = defaultdict(list), defaultdict(list), defaultdict(list)
    ended = False
    end_errors: list[str] = []
    for r in rows:
        d, name = r.get("data", {}), r.get("event", "")
        if name == "end":
            ended = True
            if d.get("errors"):
                end_errors.extend(str(e) for e in d["errors"])
            if d.get("dropped", 0):
                end_errors.append(f"dropped={d['dropped']}")
            wd = d.get("worker_drops") or {}
            if any(wd.values()):
                end_errors.append(f"worker_drops={wd}")
            continue
        if "id" not in d:
            continue
        key = (d.get("session", 0), d["id"])
        if name == "english_final":
            en[key].append((r.get("t", 0.0), d.get("text") or ""))
        elif name == "vietnamese_final":
            vi[key].append((r.get("t", 0.0), d.get("text") or "", d.get("revision")))
        elif name.startswith(INCOMPLETE):
            bad[key].append(name)
    out: dict[str, Any] = {
        "segments": [], "missing": [], "duplicate": [], "out_of_order": [],
        "incomplete_events": sum(len(v) for v in bad.values()), "leaks": [],
        "ended": ended, "end_errors": end_errors, "pass_errors": [],
    }
    first_vi: dict[tuple, dict] = {}
    en_by_pass: dict[int, int] = defaultdict(int)
    vi_by_pass: dict[int, int] = defaultdict(int)
    for key in sorted(en):
        t_en, text = en[key][0]
        p = _pass_of(t_en, starts)
        en_by_pass[p] += 1
        label = {"session": key[0], "id": key[1], "pass": p}
        if len(en[key]) > 1 or len(vi[key]) > 1:
            out["duplicate"].append(label)
        finals = vi.get(key, [])
        good = [f for f in finals if f[1].strip()]
        if not good:
            reason = ("empty vi" if finals else "skipped/incomplete only" if bad.get(key) else "no vi final")
            out["missing"].append({**label, "reason": reason})
            continue
        vi_by_pass[p] += 1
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
    out["pass_errors"] = _check_passes(en_by_pass, vi_by_pass, expected_passes, expected_per_pass)
    return out


def ok(report: dict[str, Any]) -> bool:
    return (
        report["ended"]
        and not report["end_errors"]
        and bool(report["segments"])
        and not report["missing"]
        and not report["duplicate"]
        and not report["out_of_order"]
        and not report["incomplete_events"]
        and not report["leaks"]
        and not report["pass_errors"]
    )


def main(paths: list[str], expected_per_pass: int | None = None) -> int:
    code = 0
    for path in paths:
        rep = analyze(load(path), expected_per_pass=expected_per_pass)
        print(path, "OK" if ok(rep) else "FAIL")
        print(f"  EN finals={len(rep['segments']) + len(rep['missing'])} ended={rep['ended']} "
              f"missing={len(rep['missing'])} duplicate={len(rep['duplicate'])} "
              f"out_of_order={len(rep['out_of_order'])} incomplete/skipped={rep['incomplete_events']} "
              f"leaks={len(rep['leaks'])} pass_errors={len(rep['pass_errors'])}")
        for err in rep["end_errors"] + rep["pass_errors"]:
            print("  ERROR", err)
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
