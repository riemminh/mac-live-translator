"""Phase 04 benchmark: production chain (exact > preloaded > template > LLM) vs LLM-only baseline.

Run ONE at a time on the M1 Pro with Ollama serving the model:
  uv run --locked python -m benchmarks.run_phase04 --warm-runs 3
  uv run --locked python -m benchmarks.run_phase04 --lookup-only      # no inference: LLM parts NOT RUN
Exit status is non-zero on a false hit, a template slot violation or a failed request. Raw rows: benchmarks/out/.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from benchmarks.common import ROOT, file_sha256, new_run_id, out_path, system_snapshot, write_jsonl
from benchmarks.phase04_core import FIXTURE, load_fixture, lookup_pass, run_all, workload
from benchmarks.phase04_summary import exit_status, review_list, summarize


def main(argv: list[str] | None = None) -> int:
    from mac_live_translator.config import TRANSLATION_MODEL

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=TRANSLATION_MODEL)
    ap.add_argument("--warm-runs", type=int, default=3)
    ap.add_argument("--lookup-only", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    fx = load_fixture()
    run_id = new_run_id()
    meta = {"type": "meta", "run_id": run_id, "model": args.model, "runner": "benchmarks/run_phase04.py",
            "fixture_sha256": file_sha256(FIXTURE), "n_items": len(workload(fx)), "warm_runs": args.warm_runs,
            "lookup_only": args.lookup_only, **system_snapshot()}
    if args.lookup_only:
        rows = [meta] + lookup_pass(args.model, workload(fx), args.warm_runs)
    else:
        from mac_live_translator.translation.ollama import check_ollama, translate_stream
        check_ollama(args.model)
        rows = [meta] + run_all(args.model, fx, translate_stream, args.warm_runs)
    out = Path(args.out) if args.out else out_path("phase04", run_id)
    write_jsonl(out, rows)
    print(out.relative_to(ROOT) if out.is_relative_to(ROOT) else out)
    print(json.dumps(summarize(rows), ensure_ascii=False, indent=1))
    print(json.dumps(review_list(rows), ensure_ascii=False, indent=1))
    return exit_status(rows)


if __name__ == "__main__":
    raise SystemExit(main())
