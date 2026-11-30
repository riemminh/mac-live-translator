"""Retired Gemma CLI and reusable benchmark helpers for historical reports."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from benchmarks.memory_core import adversarial, cold, persistent, warm_run
from benchmarks.memory_summary import exit_status, summarize
from benchmarks.run_text import FIXTURE as TEXT_FIXTURE

MEM_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "memory_en.json"


def run_all(sentences: list[str], fx: dict, model: str, cold_runs: int, warm_runs: int,
            translate, unload=None) -> list[dict]:
    rows: list[dict] = []
    for i in range(cold_runs):
        rows += cold(translate, model, sentences[0], fx, i, *([unload] if unload else []))
    for run in range(warm_runs):
        rows += warm_run(translate, model, sentences, fx["heldout"], fx, run)
    adv, stored_a = adversarial(translate, model, fx)
    rows += adv
    with tempfile.TemporaryDirectory(prefix="memory_bench_") as tmp:
        rows += persistent(model, stored_a, fx["pairs"], fx["heldout"], fx, Path(tmp))
    return rows


def main(argv: list[str] | None = None) -> int:
    from mac_live_translator.config import TRANSLATION_MODEL

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=TRANSLATION_MODEL)
    ap.add_argument("--cold-runs", type=int, default=1)
    ap.add_argument("--warm-runs", type=int, default=3)
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    ap.error("Legacy Gemma benchmark retired. Use benchmarks.run_replay for EnViT5.")


if __name__ == "__main__":
    raise SystemExit(main())
