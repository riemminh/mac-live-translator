"""Phase 05 benchmark helpers: incremental JSONL, percentiles, GO/NO-GO rules. No models."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, TextIO

MIN_N_P95 = 20
MIN_N_P50 = 3


class JsonlAppender:
    """Append one JSON row per call and flush, so partial runs survive a crash."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._fh: TextIO = path.open("x", encoding="utf-8")  # never overwrite

    def write(self, row: dict) -> None:
        self._fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


def pct(values: list[float], p: float) -> float | None:
    """Linear-interpolated percentile; None ("insufficient n") when too few samples."""
    need = MIN_N_P95 if p >= 95 else MIN_N_P50
    if len(values) < need:
        return None
    s = sorted(values)
    pos = (len(s) - 1) * p / 100
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def fmt(v: float | None, unit: str = "") -> str:
    return "insufficient n" if v is None else f"{v:.1f}{unit}"


def progress(label: str, i: int, n: int, ms: float, out: Callable[[str], None] = print) -> str:
    line = f"[{label}] {i + 1}/{n} {ms:.1f} ms"
    out(line)
    return line


def evaluate(g_crit: dict[str, int], c_crit: dict[str, int], g_adeq: float, c_adeq: float,
             g_p50: float | None, c_p50: float | None, w_alone: float | None,
             w_cand: float | None, w_gemma: float | None, rss_mb: float | None) -> list[dict]:
    """Apply the fixed decision rules. Missing data FAILs (never assumed to pass)."""
    crit_kinds = ("number", "time", "date", "negation")
    tot_g, tot_c = sum(g_crit.values()), sum(c_crit.values())
    zero_ok = all(c_crit.get(k, 0) == 0 for k in crit_kinds if g_crit.get(k, 0) == 0)
    r1 = tot_c <= tot_g and zero_ok
    r2 = c_adeq >= g_adeq - 0.2
    r3 = g_p50 is not None and c_p50 is not None and c_p50 <= 0.5 * g_p50
    slow_c = None if not w_alone or w_cand is None else (w_cand / w_alone - 1) * 100
    slow_g = None if not w_alone or w_gemma is None else (w_gemma / w_alone - 1) * 100
    r4 = slow_c is not None and slow_c <= 20 and (slow_g is None or slow_c <= slow_g)
    return [
        {"rule": "1 critical errors <= Gemma, zero where Gemma zero", "pass": r1,
         "value": f"cand {tot_c} {c_crit} vs gemma {tot_g} {g_crit}"},
        {"rule": "2 mean adequacy >= Gemma - 0.2", "pass": r2,
         "value": f"cand {c_adeq:.2f} vs gemma {g_adeq:.2f}"},
        {"rule": "3 warm total P50 <= 50% of Gemma", "pass": r3,
         "value": f"cand {fmt(c_p50, ' ms')} vs gemma {fmt(g_p50, ' ms')}"},
        {"rule": "4 Whisper P50 slowdown <= 20% and <= under Gemma", "pass": r4,
         "value": f"cand {'n/a' if slow_c is None else f'{slow_c:.1f}%'} "
                  f"gemma {'n/a' if slow_g is None else f'{slow_g:.1f}%'}"},
        {"rule": "5 peak RSS stated", "pass": rss_mb is not None,
         "value": "n/a" if rss_mb is None else f"{rss_mb:.0f} MB"},
    ]


def verdict(rules: list[dict]) -> str:
    return "GO" if all(r["pass"] for r in rules) else "NO-GO"
