"""Whisper decode timing under three conditions (production asr.whisper.transcribe)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from benchmarks.fastmodel_core import JsonlAppender, progress

WAV = Path(__file__).resolve().parent / "fixtures" / "audio" / "meeting_01.wav"
CHUNK_S = 5.0


def chunks(n: int = 7) -> list:
    from benchmarks.replay_core import read_wav
    pcm, rate = read_wav(WAV)
    size = int(rate * CHUNK_S)
    return [pcm[i * size:(i + 1) * size] for i in range(n) if len(pcm[i * size:(i + 1) * size]) == size]


def decode_all(audio: list, model_path: str, sink: JsonlAppender, cond: str,
               transcribe: Callable | None = None) -> list[float]:
    """Time each decode in ms. The model must already be warm."""
    if transcribe is None:
        from mac_live_translator.asr.whisper import transcribe as transcribe_fn
        transcribe = transcribe_fn
    out = []
    for i, a in enumerate(audio):
        t0 = time.perf_counter()
        text = transcribe(a, model_path)
        ms = (time.perf_counter() - t0) * 1000
        out.append(ms)
        sink.write({"type": "whisper", "cond": cond, "i": i, "decode_ms": ms, "text": text})
        progress(f"whisper {cond}", i, len(audio), ms)
    return out
