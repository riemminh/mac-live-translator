"""Replay a fixture WAV into the existing ASR + translation workers with real timing.

Production code is imported unchanged (run_asr_worker, run_translation_worker).
Feeds the capture queue without opening an audio device.
Run ONE inference benchmark at a time:
  uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav
Output: benchmarks/out/replay_<ts>_<runid>.jsonl (events with seconds since start).
Exit status non-zero on worker error or audio drops.
"""

from __future__ import annotations

import argparse
import queue
import resource
import threading
from collections import deque
from pathlib import Path

import numpy as np

from benchmarks.common import ROOT, file_sha256, new_run_id, out_path, system_snapshot
from benchmarks.replay_config import add_memory_args, engine_meta, make_config, memory_meta
from benchmarks.replay_summary import summarize
from benchmarks.replay_core import EventLog, feed, read_wav, to_blocks


def run_workers(rate: int, blocks_q: queue.Queue, log: EventLog, stop: threading.Event,
                errors: list[str], args: argparse.Namespace) -> tuple:
    """Start the production ASR and translation workers; errors are collected, not raised."""
    from mac_live_translator.asr.segmentation import run_asr_worker
    from mac_live_translator.memory.engine import build_memory
    from mac_live_translator.translation.scheduler import TranslationScheduler
    from mac_live_translator.translation.worker import run_translation_worker

    cfg = make_config(rate, args, args.memory == "on")
    memory = build_memory(cfg, log.emit)  # same public builder as pipeline/live.py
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

    jobs = {"asr": lambda: run_asr_worker(cfg, blocks_q, scheduler, log.emit, stop, dropped, recent, memory),
            "translation": lambda: run_translation_worker(cfg, scheduler, log.emit, stop, dropped, recent, memory=memory)}
    threads = [threading.Thread(target=guarded, args=(n, w), daemon=True) for n, w in jobs.items()]
    for t in threads:
        t.start()
    return threads, memory, cfg, scheduler, dropped


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", required=True)
    ap.add_argument("--tail-s", type=float, default=4.0, help="silence appended so the last segment finalizes")
    ap.add_argument("--drain-s", type=float, default=20.0, help="max wait for pending translations")
    ap.add_argument("--memory", choices=("on", "off"), default="on", help="hybrid exact memory (default on)")
    ap.add_argument("--passes", type=int, default=1, help="play the audio N times in one session")
    ap.add_argument("--pass-gap-s", type=float, default=12.0, help="silence after each pass so finals commit")
    add_memory_args(ap)
    args = ap.parse_args(argv)

    from mac_live_translator.asr.whisper import ASR_RATE, prepare_whisper, transcribe
    from mac_live_translator.config import WHISPER_MODEL
    from mac_live_translator.translation.envit5 import check_ready

    wav = Path(args.wav)
    pcm, rate = read_wav(wav)
    one = np.concatenate([pcm, np.zeros(int(rate * (args.tail_s + (args.pass_gap_s if args.passes > 1 else 0))), np.float32)])
    blocks = to_blocks(np.concatenate([one] * args.passes), rate)
    pass_starts = [round(i * len(one) / rate, 3) for i in range(args.passes)]
    print("loading EnViT5 engine (local, offline)...", flush=True)
    check_ready()  # raises ModelNotSetUp with the setup command; never downloads, no server needed
    print("loading Whisper...", flush=True)
    prepare_whisper(WHISPER_MODEL)  # raises if the model is not cached; never downloads
    transcribe(np.zeros(ASR_RATE, dtype=np.float32), WHISPER_MODEL)  # warm-up like live.run
    print(f"replaying {len(blocks)} blocks, {args.passes} pass(es)...", flush=True)

    run_id = new_run_id()
    out = out_path("replay", run_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    print(out.relative_to(ROOT) if out.is_relative_to(ROOT) else out, flush=True)
    with out.open("x", encoding="utf-8", buffering=1) as stream:
        return replay(rate, blocks, wav, pass_starts, run_id, EventLog(stream=stream), args)


def replay(rate: int, blocks: list[np.ndarray], wav: Path, pass_starts: list[float], run_id: str,
           log: EventLog, args: argparse.Namespace) -> int:
    stop = threading.Event()
    errors: list[str] = []
    meta = {"run_id": run_id, "wav": wav.name, "wav_sha256": file_sha256(wav),
                      "blocks": len(blocks), "memory": args.memory, "passes": args.passes,
                      "pass_starts": pass_starts, "memory_db": bool(args.memory_db), "runner": "benchmarks/run_replay.py", **system_snapshot()}
    q: queue.Queue = queue.Queue(maxsize=400)
    threads, memory, cfg, scheduler, worker_drops = run_workers(rate, q, log, stop, errors, args)
    log.emit("meta", {**meta, **memory_meta(cfg, memory), **engine_meta()})
    log.emit("feed_start")
    def sample(offset: float) -> None:
        with scheduler.cv:
            backlog = len(scheduler.high_jobs) + len(scheduler.low_jobs) + int(scheduler.speculative_job is not None)
        log.emit("health", {"translation_backlog": backlog, "audio_backlog": q.qsize(),
                            "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
                            "dropped": worker_drops.copy()})
        if int(offset) % 60 == 0:
            print(f"Replay {offset:.0f}s", flush=True)

    dropped = feed(blocks, q, log, progress=sample)
    log.emit("feed_end", {"dropped": dropped})
    stop.wait(args.drain_s)  # drain window; workers stay alive to finish translations
    stop.set()
    for t in threads:
        t.join(timeout=2)
    if memory is not None:
        memory.close()
    summary = summarize(log.rows)
    log.emit("replay_summary", summary)
    print({k: summary[k] for k in ("hits", "engine_calls", "per_pass")})
    sample(len(blocks) * 0.02)
    log.emit("end", {"errors": errors, "dropped": dropped, "worker_drops": worker_drops})
    return 1 if errors or dropped or any(worker_drops.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
