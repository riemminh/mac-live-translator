"""Final ASR hypothesis handling: queue the uncovered remainder, or finalize through the shared helper."""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import TYPE_CHECKING, Callable

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.pipeline.metrics import trace
from mac_live_translator.translation.models import Fragment, Segment
from mac_live_translator.translation.reconcile import maybe_finalize

if TYPE_CHECKING:
    from mac_live_translator.translation.scheduler import TranslationScheduler

QUEUE_LIMIT = 16  # shortcut: mirrors TranslationScheduler.enqueue; unify when the scheduler can set final_english atomically


def handle_final(
    seg: Segment,
    text: str,
    current: list[str],
    now: float,
    scheduler: TranslationScheduler,
    recent_final_en: deque[str],
    emit: Callable[[str, dict], None],
    dropped: dict[str, int],
    stop: threading.Event | None = None,
    memory: TranslationMemory | None = None,
) -> None:
    """Emit the final English, cover every remaining source word, and finalize when nothing is left."""
    trace(emit, seg, "final_en")
    emit("english_final", {"id": seg.id, "text": text, "latency": now - seg.started, "is_filler": seg.is_filler})
    scheduler.invalidate_from(seg, current, emit)
    with scheduler.cv:  # one lock hold: final_english and the remainder fragment appear together
        committed_words = scheduler.committed_words(seg)
        remainder = current[len(committed_words):]
        context = scheduler.build_context(recent_final_en, committed_words)
        seg.final_english = text
        frag = None
        if remainder and len(seg.fragments) == 1 and seg.fragments[0].status == "queued":
            seg.fragments[0].english = current
            seg.revision += 1
            revision = seg.revision
            scheduler.purge_obsolete_jobs()
            queue_len = len(scheduler.high_jobs)
            frag = seg.fragments[0]
        elif remainder:
            scheduler.purge_obsolete_jobs()
            if len(scheduler.high_jobs) + len(scheduler.low_jobs) >= QUEUE_LIMIT:
                dropped["translation"] += 1
                emit("translation_skipped", {"id": seg.id, "reason": "queue full; stopping to avoid lost words"})
                raise RuntimeError("Translation queue full; session stopped to avoid losing words")
            frag = Fragment(seg.revision + 1, remainder, context, time.monotonic())
            seg.fragments.append(frag)
            seg.revision += 1
            revision = seg.revision
            scheduler.high_jobs.append((seg, frag))
            scheduler.cv.notify()
            queue_len = len(scheduler.high_jobs)
    if frag and frag.status == "queued" and any(f is frag for _, f in scheduler.high_jobs):
        trace(emit, seg, "queued", fragment_id=frag.id, revision=revision, queue_size=queue_len)
        emit("coverage", {"id": seg.id, "fragment_id": frag.id, "words": len(remainder), "queue_size": queue_len})
    elif not remainder:
        maybe_finalize(seg, scheduler, recent_final_en, emit, memory=memory, stop=stop)
