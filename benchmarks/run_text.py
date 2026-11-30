"""Retired Gemma CLI and reusable benchmark helpers for historical reports."""

from __future__ import annotations

import argparse
import threading
import time
from pathlib import Path
from typing import Callable

from benchmarks.common import loaded_model_mem_mb
from benchmarks.ollama_ctl import unload_and_verify

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "text_en.json"


def one_request(translate: Callable, text: str, model: str, phase: str, run: int, idx: int) -> dict:
    """Time one streamed translation. Failures are recorded, never zeroed."""
    marks: dict[str, float] = {}
    stats: dict = {}

    def on_token(_: str) -> None:
        marks.setdefault("first_token", time.monotonic())

    row: dict = {"phase": phase, "run": run, "idx": idx, "en_words": len(text.split())}
    t0 = time.monotonic()
    try:
        vi = translate(
            text, model, on_token, threading.Event(),
            on_request_start=lambda: marks.setdefault("req", time.monotonic()),
            on_stats=stats.update,
        )
        row.update(ok=True, vi=vi, total_s=time.monotonic() - t0)
        if "first_token" in marks:
            row["first_token_s"] = marks["first_token"] - t0
    except Exception as exc:  # recorded as failure, not as a number
        row.update(ok=False, error=f"{type(exc).__name__}: {exc}"[:200])
    for key in ("load_duration", "prompt_eval_count", "prompt_eval_duration",
                "eval_count", "eval_duration", "total_duration"):
        if key in stats:
            row[f"ollama_{key}"] = stats[key]
    row.update(loaded_model_mem_mb())  # /api/ps size, not process RSS
    return row


def run_benchmark(sentences: list[str], model: str, cold_runs: int, warm_runs: int,
                  translate: Callable, unload: Callable = unload_and_verify) -> list[dict]:
    """Return result rows. Each cold run must start from a verified-unloaded model."""
    rows: list[dict] = []
    for i in range(cold_runs):
        ok, reason = unload(model)
        if not ok:  # invalid run: do not measure a possibly-warm model as cold
            rows.append({"type": "cold_invalid", "run": i, "reason": reason})
            continue
        rows.append({"type": "mem_before_cold", "run": i, **loaded_model_mem_mb()})
        rows.append({"type": "req", **one_request(translate, sentences[0], model, "cold", i, 0)})
    for run in range(warm_runs):
        for idx, text in enumerate(sentences):
            rows.append({"type": "req", **one_request(translate, text, model, "warm", run, idx)})
    rows.append({"type": "mem_after", **loaded_model_mem_mb()})
    return rows


def exit_status(rows: list[dict]) -> int:
    """1 if any cold run was invalid or any request failed, else 0."""
    bad = any(r.get("type") == "cold_invalid" or (r.get("type") == "req" and not r.get("ok"))
              for r in rows)
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    from mac_live_translator.config import TRANSLATION_MODEL

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=TRANSLATION_MODEL)
    ap.add_argument("--cold-runs", type=int, default=1)
    ap.add_argument("--warm-runs", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0, help="use only first N sentences")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    ap.error("Legacy Gemma benchmark retired. Use benchmarks.run_replay for EnViT5.")


if __name__ == "__main__":
    raise SystemExit(main())
