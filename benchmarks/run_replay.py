"""Replay a fixture WAV into the existing ASR + translation workers with real timing.

Production code is imported unchanged (run_asr_worker, run_translation_worker).
No audio device is used; blocks are fed to the same queue the live capture fills.
Run ONE inference benchmark at a time:
  uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav
Output: benchmarks/out/replay_<ts>_<runid>.jsonl (events with seconds since start).
Exit status non-zero on worker error or audio drops.
"""

from __future__ import annotations

import argparse
import queue
import threading
from collections import deque
from pathlib import Path

import numpy as np

from benchmarks.common import ROOT, file_sha256, new_run_id, out_path, system_snapshot
from benchmarks.replay_core import EventLog, feed, read_wav, to_blocks


def run_workers(rate: int, blocks_q: queue.Queue, log: EventLog, stop: threading.Event,
                errors: list[str]) -> list[threading.Thread]:
    """Start the production ASR and translation workers; errors are collected, not raised."""
    from mac_live_translator.asr.segmentation import run_asr_worker
    from mac_live_translator.config import Config
    from mac_live_translator.translation.scheduler import TranslationScheduler
    from mac_live_translator.translation.worker import run_translation_worker

    cfg = Config(input_device=-1, input_name="replay", output_device=-1, output_name="replay",
                 sample_rate=rate)
    lock = threading.Lock()
    scheduler = TranslationScheduler(lock, threading.Condition(lock))
    dropped = {"audio": 0, "translation": 0}
    recent: deque[str] = deque(maxlen=2)

    def guarded(name: str, work) -> None:
        try:
            work()
        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}: {exc}"[:200])
            stop.set()

    jobs = {"asr": lambda: run_asr_worker(cfg, blocks_q, scheduler, log.emit, stop, dropped, recent),
            "translation": lambda: run_translation_worker(cfg, scheduler, log.emit, stop, dropped, recent)}
    threads = [threading.Thread(target=guarded, args=(n, w), daemon=True) for n, w in jobs.items()]
    for t in threads:
        t.start()
    return threads


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", required=True)
    ap.add_argument("--tail-s", type=float, default=4.0, help="silence appended so the last segment finalizes")
    ap.add_argument("--drain-s", type=float, default=20.0, help="max wait for pending translations")
    args = ap.parse_args(argv)

    from mac_live_translator.asr.whisper import ASR_RATE, prepare_whisper, transcribe
    from mac_live_translator.config import TRANSLATION_MODEL, WHISPER_MODEL
    from mac_live_translator.translation.ollama import check_ollama, translate

    wav = Path(args.wav)
    pcm, rate = read_wav(wav)
    blocks = to_blocks(np.concatenate([pcm, np.zeros(int(rate * args.tail_s), np.float32)]), rate)
    check_ollama(TRANSLATION_MODEL)
    prepare_whisper(WHISPER_MODEL)  # raises if the model is not cached; never downloads
    transcribe(np.zeros(ASR_RATE, dtype=np.float32), WHISPER_MODEL)  # warm-up like live.run
    translate("Hello.", TRANSLATION_MODEL)

    run_id, log, stop = new_run_id(), EventLog(), threading.Event()
    errors: list[str] = []
    log.emit("meta", {"run_id": run_id, "wav": wav.name, "wav_sha256": file_sha256(wav),
                      "blocks": len(blocks), "runner": "benchmarks/run_replay.py", **system_snapshot()})
    q: queue.Queue = queue.Queue(maxsize=400)
    threads = run_workers(rate, q, log, stop, errors)
    log.emit("feed_start")
    dropped = feed(blocks, q, log)
    log.emit("feed_end", {"dropped": dropped})
    stop.wait(args.drain_s)  # drain window; workers stay alive to finish translations
    stop.set()
    for t in threads:
        t.join(timeout=2)
    log.emit("end", {"errors": errors, "dropped": dropped})
    out = out_path("replay", run_id)
    log.write(out)
    print(out.relative_to(ROOT) if out.is_relative_to(ROOT) else out)
    return 1 if errors or dropped else 0


if __name__ == "__main__":
    raise SystemExit(main())
