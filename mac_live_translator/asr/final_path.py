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
    boundary: str | None = None,
) -> None:
    """Emit the final English, cover every remaining source word, and finalize when nothing is left."""
    trace(emit, seg, "final_en")
    emit("english_final", {"id": seg.id, "text": text, "latency": now - seg.started, "is_filler": seg.is_filler,
                           **({"boundary": boundary} if boundary else {})})
    scheduler.invalidate_from(seg, current, emit)
    with scheduler.cv:  # one lock hold: final_english and the full-sentence fragment appear together
        seg.final_english = text
        frag = seg.fragments[0] if len(seg.fragments) == 1 else None
        if not current or (frag is not None and frag.english == current and not frag.cancel.is_set()):
            frag, queued = None, False  # nothing to translate, or an existing result whose source equals the final EN
        else:
            # Earlier fragments and drafts are provisional previews: the final is ONE translation of the whole sentence.
            scheduler.cancel_fragments(seg.fragments)
            seg.fragments = []
            scheduler.purge_obsolete_jobs()
            if len(scheduler.high_jobs) + len(scheduler.low_jobs) >= QUEUE_LIMIT:
                dropped["translation"] += 1
                emit("translation_skipped", {"id": seg.id, "reason": "queue full; stopping to avoid lost words"})
                raise RuntimeError("Translation queue full; session stopped to avoid losing words")
            context = scheduler.build_context(recent_final_en, [])
            frag = Fragment(seg.revision + 1, current, context, time.monotonic(), start=0)
            seg.fragments.append(frag)
            seg.revision += 1
            revision = seg.revision
            scheduler.high_jobs.append((seg, frag))
            scheduler.cv.notify()
            queue_len = len(scheduler.high_jobs)
            queued = True
    if queued:
        trace(emit, seg, "queued", fragment_id=frag.id, revision=revision, queue_size=queue_len)
        emit("coverage", {"id": seg.id, "fragment_id": frag.id, "words": len(current), "queue_size": queue_len})
    else:
        maybe_finalize(seg, scheduler, recent_final_en, emit, memory=memory, stop=stop)  # no-op while a reused job runs
