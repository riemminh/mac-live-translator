"""Exact-memory benchmark: LLM-only baseline vs hybrid (production TranslationMemory + Ollama).

Run ONE at a time (needs Ollama with the translation model):
  uv run --locked python -m benchmarks.run_memory --cold-runs 3 --warm-runs 3
Exit status is non-zero on any failed request, invalid cold run, or false hit.
Raw rows go to benchmarks/out/ (git-ignored, unique name, never overwritten).
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from benchmarks.common import ROOT, file_sha256, new_run_id, out_path, system_snapshot, write_jsonl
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
    from mac_live_translator.translation.ollama import check_ollama, translate_stream

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=TRANSLATION_MODEL)
    ap.add_argument("--cold-runs", type=int, default=1)
    ap.add_argument("--warm-runs", type=int, default=3)
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    check_ollama(args.model)
    sentences = json.loads(TEXT_FIXTURE.read_text(encoding="utf-8"))["sentences"]
    fx = json.loads(MEM_FIXTURE.read_text(encoding="utf-8"))
    run_id = new_run_id()
    meta = {"type": "meta", "run_id": run_id, "model": args.model, "runner": "benchmarks/run_memory.py",
            "fixture_sha256": file_sha256(TEXT_FIXTURE), "memory_fixture_sha256": file_sha256(MEM_FIXTURE),
            "n_sentences": len(sentences), "n_heldout": len(fx["heldout"]),
            "cold_runs": args.cold_runs, "warm_runs": args.warm_runs, **system_snapshot()}
    rows = [meta] + run_all(sentences, fx, args.model, args.cold_runs, args.warm_runs, translate_stream)
    out = Path(args.out) if args.out else out_path("memory", run_id)
    write_jsonl(out, rows)
    print(out.relative_to(ROOT) if out.is_relative_to(ROOT) else out)
    print(json.dumps(summarize(rows), ensure_ascii=False, indent=1))
    status = exit_status(rows)
    if status:
        print("FAILED: failed request, invalid cold run, or false hit; see output file")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
