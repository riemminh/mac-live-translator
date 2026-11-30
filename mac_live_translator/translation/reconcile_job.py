"""Reconciliation job: stream a full-sentence retranslation, cancellable by Stop or segment end."""

from __future__ import annotations

import threading
from collections import deque
from typing import Callable

from mac_live_translator.config import Config
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.pipeline.metrics import trace
from mac_live_translator.translation.cancel import SegmentCancel, job_cancel
from mac_live_translator.translation.models import Segment
from mac_live_translator.translation.envit5 import TranslationCancelled, translate_stream
from mac_live_translator.translation.reconcile import maybe_finalize
from mac_live_translator.translation.scheduler import TranslationScheduler


def execute_reconcile_job(
    cfg: Config,
    scheduler: TranslationScheduler,
    seg: Segment,
    rec_text: str,
    emit: Callable[[str, dict], None],
    recent_final_en: deque[str],
    speech_pipe: object = None,
    memory: TranslationMemory | None = None,
    stop: threading.Event | None = None,
) -> None:
    """Retranslate the full finalized English sentence; after Stop nothing is emitted or committed."""
    stop = stop or threading.Event()
    cancel = job_cancel(stop, SegmentCancel(seg))
    if cancel.is_set():
        return
    trace(emit, seg, "reconciliation_start")
    hit = memory.lookup(rec_text, seg.fragments[0].context if seg.fragments else "", ("full",)) if memory else None
    try:
        rec_result = hit.vi if hit else translate_stream(rec_text, cfg.translation_model, lambda _t: None, cancel)
    except TranslationCancelled:
        return
    except Exception as exc:
        if cancel.is_set():
            return
        emit("translation_delayed", {"id": seg.id, "reason": f"reconciliation failed: {exc}"})
        maybe_finalize(seg, scheduler, recent_final_en, emit, speech_pipe=speech_pipe, memory=memory, stop=stop)
        return
    with scheduler.cv:
        if cancel.is_set():
            return
        seg.reconciled = True
        for f in seg.fragments:
            f.status = "done"
    trace(emit, seg, "reconciliation_done")
    maybe_finalize(seg, scheduler, recent_final_en, emit, reconciled_text=rec_result, speech_pipe=speech_pipe,
                   memory=memory, tier=hit.tier if hit else "llm", stop=stop,
                   tier_meta=hit.meta if hit else None)
