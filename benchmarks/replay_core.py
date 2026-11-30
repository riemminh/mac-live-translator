"""Non-inference parts of the audio replay: WAV loading, chunking, timing, event log."""

from __future__ import annotations

import json
import queue
import threading
import time
import wave
from pathlib import Path
from typing import Any, Callable, TextIO

import numpy as np

BLOCK_S = 0.02  # same 20 ms block size as live capture (blocksize = rate * 0.02)


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """Read 16-bit mono WAV as float32 in [-1, 1]. Raises ValueError on other formats."""
    with wave.open(str(path), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError("fixture must be 16-bit mono PCM WAV")
        rate = w.getframerate()
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0, rate


def to_blocks(pcm: np.ndarray, rate: int, block_s: float = BLOCK_S) -> list[np.ndarray]:
    """Split mono PCM into (n, 2) float32 blocks like the live stereo capture.

    The last partial block is zero-padded so every block has the same size.
    """
    size = int(rate * block_s)
    pad = (-len(pcm)) % size
    padded = np.concatenate([pcm, np.zeros(pad, dtype=np.float32)]) if pad else pcm
    return [np.repeat(padded[i:i + size, None], 2, axis=1) for i in range(0, len(padded), size)]


def schedule(n_blocks: int, block_s: float = BLOCK_S) -> list[float]:
    """Offsets (seconds from start) at which each block is delivered."""
    return [i * block_s for i in range(n_blocks)]


class EventLog:
    """Thread-safe event recorder; `emit` has the same signature as the pipeline's."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, stream: TextIO | None = None) -> None:
        self.stream = stream
        self.clock = clock
        self.t0 = clock()
        self.rows: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def emit(self, event: str, data: dict | None = None) -> None:
        with self._lock:
            row = {"t": round(self.clock() - self.t0, 4), "event": event, "data": data or {}}
            self.rows.append(row)
            if self.stream is not None:
                self.stream.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    def write(self, path: Path) -> None:
        """Write JSONL; refuses to overwrite an existing file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as fh, self._lock:
            for row in self.rows:
                fh.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def feed(blocks: list[np.ndarray], q: queue.Queue, log: EventLog,
         clock: Callable[[], float] = time.monotonic,
         sleep: Callable[[float], None] = time.sleep, block_s: float = BLOCK_S,
         progress: Callable[[float], None] | None = None) -> int:
    """Deliver blocks in real time as (seq, monotonic_stamp, block). Returns dropped count.

    Full queue drops the block (the live capture drops the oldest; here a seq gap
    is what the ASR worker sees either way) and logs an `audio_dropped` event.
    """
    start = clock()
    dropped = 0
    next_sample = 0.0
    for i, (off, block) in enumerate(zip(schedule(len(blocks), block_s), blocks), start=1):
        wait = start + off - clock()
        if wait > 0:
            sleep(wait)
        if progress is not None and off >= next_sample:
            progress(off)
            next_sample += 1.0
        try:
            q.put_nowait((i, clock(), block))
        except queue.Full:
            dropped += 1
            log.emit("audio_dropped", {"seq": i})
    return dropped
