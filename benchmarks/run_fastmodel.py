"""Phase 05 fast-model benchmark. One warm run, run stages one at a time.

  uv run --locked python -m benchmarks.run_fastmodel ct2
Gemma and Gemma-dependent Whisper comparison are historical.
Raw output: benchmarks/out/fastmodel_<stage>_<ts>.jsonl (git-ignored, never overwritten).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

from benchmarks.common import OUT_DIR, new_run_id, out_path, system_snapshot
from benchmarks.fastmodel_core import JsonlAppender, pct
from benchmarks.fastmodel_gemma import run_pass, start_loop
from benchmarks.fastmodel_whisper import chunks, decode_all

SET = Path(__file__).resolve().parent / "fixtures" / "fastmodel_set.json"
CT2_MODEL = "/tmp/p05-models/opus-mt-en-vi-ct2-int8"
CT2_PY = "/tmp/p05-venv/bin/python"
WORKER = str(Path(__file__).resolve().parent / "ct2_worker.py")
GEMMA = "translategemma:4b"


def snap() -> dict:
    from benchmarks.common import sh
    top = sh("top", "-l", "1", "-n", "0")
    return {"vm_stat": sh("vm_stat").splitlines()[:6], "pressure": sh("memory_pressure").splitlines()[-1:],
            "top": [ln for ln in top.splitlines() if ln.startswith(("CPU usage", "PhysMem", "Load"))]}


def load_set() -> list[dict]:
    return json.loads(SET.read_text())["sentences"]


def stage_gemma(sink: JsonlAppender) -> int:
    sink.write({"type": "env", **system_snapshot(), "snap": snap()})
    rows = run_pass(load_set(), GEMMA, sink, "gemma")
    return 1 if any(not r.get("ok") for r in rows) else 0


def stage_ct2(path: Path) -> int:
    cmd = [CT2_PY, WORKER, "passes", CT2_MODEL, str(SET), str(path)]
    return subprocess.run(cmd).returncode


def stage_whisper(sink: JsonlAppender, intra: int, beam: int, prefix: int) -> int:
    from mac_live_translator.asr.whisper import prepare_whisper, transcribe
    from mac_live_translator.config import WHISPER_MODEL
    mp = prepare_whisper(WHISPER_MODEL)
    audio, sents = chunks(), load_set()
    transcribe(audio[0], mp)  # untimed warm-up (model load)
    sink.write({"type": "env", **system_snapshot(), "snap": snap(), "n_chunks": len(audio)})
    decode_all(audio, mp, sink, "alone")
    # condition (ii): CT2 candidate loops in another process
    stop = OUT_DIR / f"ct2_stop_{new_run_id()}"
    loop_out = out_path("fastmodel_ct2loop", new_run_id())
    proc = subprocess.Popen([CT2_PY, WORKER, "loop", CT2_MODEL, str(SET), str(loop_out), str(stop),
                             str(intra), str(beam), str(prefix)])
    time.sleep(3)
    sink.write({"type": "snap", "cond": "ct2_before", **snap()})
    decode_all(audio, mp, sink, "with_ct2")
    sink.write({"type": "snap", "cond": "ct2_after", **snap()})
    stop.touch()
    proc.wait(timeout=60)
    stop.unlink()
    sink.write({"type": "ct2_loop_file", "path": str(loop_out)})
    # condition (iii): TranslateGemma loops via Ollama
    ev = threading.Event()
    th, grows = start_loop(sents, GEMMA, ev)
    time.sleep(5)
    sink.write({"type": "snap", "cond": "gemma_before", **snap()})
    decode_all(audio, mp, sink, "with_gemma")
    sink.write({"type": "snap", "cond": "gemma_after", **snap()})
    ev.set()
    th.join(timeout=60)
    for r in grows:
        sink.write({"type": "gemma_loop", **r})
    return 0


def summarize(path: Path) -> dict:
    rows = [json.loads(ln) for ln in path.read_text().splitlines()]
    out: dict = {}
    for r in rows:
        if r["type"] == "whisper":
            out.setdefault(r["cond"], []).append(r["decode_ms"])
    return {k: {"n": len(v), "p50": pct(v, 50), "max": max(v)} for k, v in out.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["gemma", "ct2", "whisper"])
    ap.add_argument("--intra", type=int, default=2)
    ap.add_argument("--beam", type=int, default=4)
    ap.add_argument("--prefix", type=int, default=0)
    a = ap.parse_args()
    if a.stage in ("gemma", "whisper"):
        ap.error("Legacy Gemma benchmark retired. Use benchmarks.run_replay for EnViT5.")
    path = out_path(f"fastmodel_{a.stage}", new_run_id())
    if a.stage == "ct2":
        return stage_ct2(path)
    sink = JsonlAppender(path)
    print(f"output: {path}")
    try:
        return stage_gemma(sink) if a.stage == "gemma" else stage_whisper(sink, a.intra, a.beam, a.prefix)
    finally:
        sink.close()


if __name__ == "__main__":
    sys.exit(main())
