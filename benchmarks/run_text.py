"""Baseline text translation benchmark: cold (model unloaded) then warm runs.

Uses the production `translate_stream` unchanged, against local Ollama only.
Run ONE at a time:  uv run --locked python -m benchmarks.run_text --warm-runs 3
Records the sentence text only inside benchmarks/out/ (git-ignored).
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from pathlib import Path

import requests

from benchmarks.common import (
    OUT_DIR, ROOT, file_sha256, ollama_rss_mb, system_snapshot, write_jsonl,
)
from mac_live_translator.config import OLLAMA_URL, TRANSLATION_MODEL
from mac_live_translator.translation.ollama import check_ollama, translate_stream

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "text_en.json"


def unload(model: str) -> None:
    """Ask local Ollama to evict the model so the next request is cold."""
    with requests.Session() as s:
        s.trust_env = False
        s.post(f"{OLLAMA_URL}/api/generate", json={"model": model, "keep_alive": 0}, timeout=30)
    time.sleep(2)


def one_request(text: str, model: str, phase: str, run: int, idx: int) -> dict:
    """Time one streamed translation. Failures are recorded, never zeroed."""
    marks: dict[str, float] = {}
    stats: dict = {}

    def on_token(_: str) -> None:
        marks.setdefault("first_token", time.monotonic())

    row: dict = {"phase": phase, "run": run, "idx": idx, "en_words": len(text.split())}
    t0 = time.monotonic()
    try:
        vi = translate_stream(
            text, model, on_token, threading.Event(),
            on_request_start=lambda: marks.setdefault("req", time.monotonic()),
            on_stats=stats.update,
        )
        t1 = time.monotonic()
        row.update(ok=True, vi=vi, total_s=t1 - t0)
        if "first_token" in marks:
            row["first_token_s"] = marks["first_token"] - t0
    except Exception as exc:  # recorded as failure, not as a number
        row.update(ok=False, error=f"{type(exc).__name__}: {exc}"[:200])
    for key in ("load_duration", "prompt_eval_count", "prompt_eval_duration",
                "eval_count", "eval_duration", "total_duration"):
        if key in stats:
            row[f"ollama_{key}"] = stats[key]
    row.update(ollama_rss_mb())
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=TRANSLATION_MODEL)
    ap.add_argument("--warm-runs", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0, help="use only first N sentences")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    check_ollama(args.model)
    sentences = json.loads(FIXTURE.read_text(encoding="utf-8"))["sentences"]
    if args.limit:
        sentences = sentences[: args.limit]
    meta = {"type": "meta", "model": args.model, "fixture_sha256": file_sha256(FIXTURE),
            "n_sentences": len(sentences), "warm_runs": args.warm_runs,
            "runner": "benchmarks/run_text.py", **system_snapshot()}
    rows: list[dict] = [meta]

    unload(args.model)
    rows.append({"type": "mem_before_cold", **ollama_rss_mb()})
    # Cold: only the very first request after unload is cold; label it explicitly.
    rows.append({"type": "req", **one_request(sentences[0], args.model, "cold_first", 0, 0)})
    for run in range(args.warm_runs):
        for idx, text in enumerate(sentences):
            rows.append({"type": "req", **one_request(text, args.model, "warm", run, idx)})
    rows.append({"type": "mem_after", **ollama_rss_mb()})

    out = Path(args.out) if args.out else OUT_DIR / f"text_{time.strftime('%Y%m%d_%H%M%S')}.jsonl"
    write_jsonl(out, rows)
    print(out.relative_to(ROOT) if out.is_relative_to(ROOT) else out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
