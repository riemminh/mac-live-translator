"""Objective check of a replay artifact: does a Vietnamese final contain earlier sentences?

Usage: python -m benchmarks.replay_check benchmarks/out/replay_*.jsonl
Checks per segment: VI/EN word ratio <= MAX_RATIO, no 4-word run shared with an earlier VI final,
and (reported only) adjacent repeated words. Reads the artifact; writes nothing.
"""

from __future__ import annotations

import json
import sys

MAX_RATIO = 2.5
GRAM = 4


def finals(path: str) -> tuple[dict[int, str], dict[int, str]]:
    en: dict[int, str] = {}
    vi: dict[int, str] = {}
    for line in open(path, encoding="utf-8"):
        row = json.loads(line)
        data = row.get("data", {})
        if row.get("event") == "english_final":
            en[data["id"]] = data["text"]
        elif row.get("event") == "vietnamese_final":
            vi[data["id"]] = data.get("text") or ""
    return en, vi


def grams(text: str) -> set[tuple[str, ...]]:
    w = text.lower().replace(".", " ").replace(",", " ").split()
    return {tuple(w[i:i + GRAM]) for i in range(len(w) - GRAM + 1)}


def check(en: dict[int, str], vi: dict[int, str]) -> list[dict]:
    rows = []
    for i in sorted(en):
        v = vi.get(i, "")
        ratio = len(v.split()) / max(1, len(en[i].split()))
        earlier = set().union(*(grams(vi[j]) for j in vi if j < i)) if i > min(en) else set()
        words = v.lower().split()
        rows.append({"id": i, "ratio": round(ratio, 2), "has_vi": bool(v),
                     "leak": ratio > MAX_RATIO or bool(grams(v) & earlier),
                     "repeated_word": any(a == b for a, b in zip(words, words[1:]))})
    return rows


if __name__ == "__main__":
    for path in sys.argv[1:]:
        result = check(*finals(path))
        print(path, "LEAK" if any(r["leak"] for r in result) else "no leak")
        for r in result:
            print(r)
