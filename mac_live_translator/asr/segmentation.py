"""Continuous streaming audio segmentation, RMS voice detection, and overlapping ASR worker."""

from __future__ import annotations

import math
import queue
import threading
import time
from collections import deque
from typing import TYPE_CHECKING, Callable

import numpy as np
import scipy.signal

from mac_live_translator.asr.final_path import handle_final
from mac_live_translator.asr.stability import common, key, tokens
from mac_live_translator.asr.whisper import ASR_RATE, transcribe
from mac_live_translator.config import Config
from mac_live_translator.pipeline.metrics import trace, trace_id
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.translation.models import Segment
from mac_live_translator.translation.policy import UNSAFE_ENDINGS, is_filler
from mac_live_translator.translation.speculative import select_speculative_candidate

MIN_FRAGMENT_WORDS = 8  # stable words before a mid-sentence fragment is translated (was 4; Phase 06 L3, A/B this)

if TYPE_CHECKING:
    from mac_live_translator.translation.scheduler import TranslationScheduler

LONG_SEGMENT_S = 4.0  # after this much audio a short pause ends the segment, before the 7 s cut lands mid-word
LONG_SEGMENT_PAUSE_S = 0.3


def silence_needed(audio_s: float, punctuated: bool) -> float:
    """Silence that ends a segment: shorter after sentence punctuation, and shorter again once the segment is long."""
    base = 0.55 if punctuated else 0.85
    return min(base, LONG_SEGMENT_PAUSE_S) if audio_s >= LONG_SEGMENT_S else base


def fragment_candidate(pending: list[str]) -> list[str] | None:
    """Stable words to translate now as a mid-sentence fragment, or None to wait for more."""
    if len(pending) < MIN_FRAGMENT_WORDS:
        return None
    cut = min(len(pending), max(8, MIN_FRAGMENT_WORDS))
    boundaries = [i + 1 for i, w in enumerate(pending[:cut])
                  if i >= MIN_FRAGMENT_WORDS - 1 and w.endswith((",", ";", ":", ".", "?", "!"))]
    if boundaries:
        cut = boundaries[-1]
    elif cut == len(pending) and not pending[-1].endswith((".", "?", "!")):
        cut -= 1
    while cut > 0 and key(pending[cut - 1]) in UNSAFE_ENDINGS:
        cut -= 1
    if cut >= MIN_FRAGMENT_WORDS and len({key(w) for w in pending[:cut]}) >= 3:
        return pending[:cut]
    return None


def run_asr_worker(
    cfg: Config,
    blocks: queue.Queue[tuple[int, float, np.ndarray]],
    scheduler: TranslationScheduler,
    emit: Callable[[str, dict], None],
    stop: threading.Event,
    dropped: dict[str, int],
    recent_final_en: deque[str],
    memory: TranslationMemory | None = None,
) -> None:
    """Read captured audio blocks, segment by speech/pause boundaries, and decode via MLX Whisper."""
    audio: deque[np.ndarray] = deque()
    samples = active = decoded_samples = last_voiced_sample = decoded_voiced_sample = number = last_seq = 0
    seg: Segment | None = None
    last_voice = last_decode = last_spec_at = 0.0
    last_spec: list[str] = []
    rate = cfg.sample_rate

    def decode(final: bool, boundary: str = "natural") -> None:  # boundary: natural | forced_max_len (7 s cut)
        nonlocal last_decode, decoded_samples, decoded_voiced_sample, last_spec, last_spec_at
        assert seg is not None
        if samples < int(0.45 * rate):
            return
        reused = bool(final and seg.previous and last_voiced_sample <= decoded_voiced_sample)
        t0 = time.monotonic()
        if reused:
            text = seg.previous
        else:
            signal = np.concatenate(tuple(audio))[-int(7 * rate):]
            pcm = scipy.signal.resample_poly(signal, ASR_RATE, rate).astype(np.float32)
            decode_start = time.monotonic()
            text = transcribe(pcm, cfg.whisper_model).strip()
            emit("asr_latency", {"ms": (time.monotonic() - decode_start) * 1000})
        now = time.monotonic()
        trace_id(emit, seg.id, "asr_decode", final=final, reused=reused, ms=(now - t0) * 1000, audio_s=samples / rate)
        last_decode = now
        decoded_samples = samples
        decoded_voiced_sample = last_voiced_sample
        if not text or text.casefold() in {"[music]", "(music)"}:
            return
        if seg.first_en_at is None:
            seg.first_en_at = now
            trace(emit, seg, "first_en_ready")
        current = tokens(text)
        seg.is_filler = is_filler(current)

        if final:
            trace(emit, seg, "speech_end", voiced_end=last_voice, boundary=boundary)
            handle_final(seg, text, current, now, scheduler, recent_final_en, emit, dropped, stop, memory, boundary)
            return

        previous = tokens(seg.previous)
        stable_count = common(previous, current)
        stable_words = current[:stable_count]
        stable_text = " ".join(stable_words)
        if stable_text and stable_text != seg.stable:
            seg.stable_since = seg.previous_at
            seg.stable_en_at = now
            trace(emit, seg, "stable")
        seg.stable = stable_text
        seg.previous = text
        seg.previous_at = now
        emit("english_partial", {"id": seg.id, "text": text, "stable": stable_text, "latency": now - seg.started, "is_filler": seg.is_filler})
        scheduler.invalidate_from(seg, current, emit)
        with scheduler.cv:
            prefix = scheduler.committed_words(seg)
        pending = stable_words[len(prefix):]

        candidate = fragment_candidate(pending)

        if candidate:
            trace(emit, seg, "eligible", stable_wait=now - seg.stable_since)
            scheduler.enqueue(seg, candidate, scheduler.context(recent_final_en, prefix), dropped, emit,
                              start=len(prefix))
        elif cfg.fast_preview:
            spec = select_speculative_candidate(seg, current, prefix, last_spec, last_spec_at, now)
            if spec:
                last_spec = spec
                last_spec_at = now
                scheduler.set_speculative(seg, spec, scheduler.context(recent_final_en, prefix))

    while not stop.is_set():
        try:
            current_seq, stamp, block = blocks.get(timeout=0.2)
        except queue.Empty:
            continue
        if last_seq and current_seq != last_seq + 1:
            if seg and seg.previous:
                emit("translation_skipped", {"id": seg.id, "reason": "audio overflow"})
                with scheduler.cv:
                    cancelled_revision = seg.revision  # the run being cancelled; carried so the UI clears <= it only
                    seg.cancelled = True
                    scheduler.cancel_fragments(seg.fragments)
                    seg.fragments.clear()
                    seg.revision += 1
                    scheduler.purge_obsolete_jobs()
                emit("vietnamese_cancelled", {"id": seg.id, "revision": cancelled_revision})
            audio.clear()
            samples = active = decoded_samples = last_voiced_sample = decoded_voiced_sample = 0
            seg = None
            scheduler.set_speaking(False)
        last_seq = current_seq
        mono = block.mean(axis=1).astype(np.float32)
        rms = float(np.sqrt(np.mean(np.square(mono, dtype=np.float64))))
        voiced = math.isfinite(rms) and rms >= cfg.min_rms
        if voiced and not active:
            active = 1
            number += 1
            seg = Segment(number, stamp)
            last_decode = stamp
            scheduler.set_speaking(True)
            last_spec = []
            last_spec_at = 0.0
        if not active:
            continue
        assert seg is not None
        audio.append(mono)
        samples += len(mono)
        if voiced:
            last_voice = stamp + len(mono) / rate
            last_voiced_sample = samples
        now = time.monotonic()
        if (now - last_decode >= 0.5 and samples - decoded_samples >= int(0.45 * rate)
                and samples >= int(0.5 * rate) and voiced):
            decode(False)
        pause = stamp + len(mono) / rate - last_voice
        boundary = silence_needed(samples / rate, seg.previous.rstrip().endswith((".", "?", "!")))
        natural = samples >= int(1.2 * rate) and pause >= boundary
        if natural or samples >= int(7 * rate):
            decode(True, "natural" if natural else "forced_max_len")
            audio.clear()
            samples = active = decoded_samples = last_voiced_sample = decoded_voiced_sample = 0
            seg = None
            scheduler.set_speaking(False)
            last_spec = []
