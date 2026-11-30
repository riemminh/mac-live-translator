"""Phase 06 F: Whisper decode alone vs beside the envit5 / AnViMt loop worker (one at a time).

  HF_HUB_OFFLINE=1 uv run --locked python -m benchmarks.f_whisper
Raw output: benchmarks/out/fastmodel_fwhisper_<ts>.jsonl (git-ignored). Gemma figures are reused
from the Phase 05 whisper artifact (same chunks), not re-measured.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from benchmarks.common import OUT_DIR, new_run_id, out_path, system_snapshot
from benchmarks.fastmodel_core import JsonlAppender
from benchmarks.fastmodel_whisper import chunks, decode_all

HERE = Path(__file__).resolve().parent
SET = str(HERE / "fixtures" / "fastmodel_set.json")
CANDS = {
    "with_envit5": ("/tmp/f_envit5/bin/python", str(HERE / "f_envit5_worker.py"), "/tmp/f_envit5_ct2", "4"),
    "with_anvimt": ("/tmp/f_anvimt/bin/python", str(HERE / "f_anvimt_worker.py"), "/tmp/f_anvimt_model", "1"),
}


def main() -> int:
    from mac_live_translator.asr.whisper import prepare_whisper, transcribe
    from mac_live_translator.config import WHISPER_MODEL
    mp = prepare_whisper(WHISPER_MODEL)
    audio = chunks()
    transcribe(audio[0], mp)  # untimed warm-up
    sink = JsonlAppender(out_path("fastmodel_fwhisper", new_run_id()))
    sink.write({"type": "env", **system_snapshot(), "n_chunks": len(audio)})
    decode_all(audio, mp, sink, "alone")
    for cond, (py, worker, model, beam) in CANDS.items():
        stop = OUT_DIR / f"f_stop_{new_run_id()}"
        loop = out_path(f"fastmodel_floop_{cond}", new_run_id())
        proc = subprocess.Popen([py, worker, "loop", model, SET, str(loop), str(stop), "2", beam, "0"])
        time.sleep(4)
        decode_all(audio, mp, sink, cond)
        stop.touch()
        proc.wait(timeout=60)
        stop.unlink()
        sink.write({"type": "loop_file", "cond": cond, "path": str(loop)})
    sink.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
