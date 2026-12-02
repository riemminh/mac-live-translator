"""Worker routine for streaming speculative preview translation (provisional only, never stored)."""

from __future__ import annotations

import threading
import time
from typing import Callable

from mac_live_translator.config import Config
from mac_live_translator.memory.chain import looks_complete
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.pipeline.metrics import text_hash, trace_id
from mac_live_translator.translation.job_ids import job_ids, source_en
from mac_live_translator.translation.cancel import job_cancel
from mac_live_translator.translation.models import SpeculativeJob
from mac_live_translator.translation.envit5 import TranslationCancelled, translate_stream
from mac_live_translator.translation.scheduler import TranslationScheduler


def execute_speculative_job(
    cfg: Config,
    scheduler: TranslationScheduler,
    job: SpeculativeJob,
    emit: Callable[[str, dict], None],
    stop: threading.Event,
    memory: TranslationMemory | None = None,
) -> None:
    """Show an early draft: exact memory hit first (read-only), else stream the LLM.

    A draft is never committed to memory. Every emit re-checks stop and the job's cancel event
    under the scheduler lock, the same lock cancel_speculative and invalidate_from hold.
    """
    cancel = job_cancel(stop, job.cancel_event)
    text_en = " ".join(job.english)
    info = {"text_hash": text_hash(text_en), "queue_age": time.monotonic() - job.created_at,
            **job_ids("speculative", job.segment_id, job.revision, job.created_at), **source_en(text_en)}
    if cancel.is_set():
        return  # never started: no work wasted, nothing emitted (also after Stop)

    def note(stage: str, **extra: object) -> None:
        if not stop.is_set():  # after Stop nothing is emitted
            trace_id(emit, job.segment_id, stage, **info, **extra)

    # shortcut: one outcome trace per started draft (spec_started = completed + cancelled), so Stop emits nothing
    def draft(text: str, tier: str, meta: dict | None = None) -> None:
        """Show a draft that never replaces stable caption text and never repeats the visible text."""
        seg = job.seg
        with scheduler.cv:
            if cancel.is_set():
                return
            shown = text.strip()
            if seg is not None:
                if seg.revision != job.revision:
                    return  # the segment moved on: this candidate is stale
                done = [f for f in seg.fragments if f.vietnamese and f.status == "done"]
                if len(done) != len(seg.fragments):
                    return  # a stable prefix is still translating: a suffix-only draft would replace it
                shown = " ".join(p for p in ([f.vietnamese for f in done] + [shown]) if p)  # compose, never replace
                if shown == seg.shown_vi:
                    return
                seg.shown_vi = shown
            emit("vietnamese_partial", {
                "id": job.segment_id,
                "text": shown,
                "status": "draft",
                "is_draft": True,
                "is_speculative": True,
                "revision": job.revision,
                "received_at": time.monotonic(),
                "tier": tier,
                **job_ids("speculative", job.segment_id, job.revision, job.created_at),
                **(meta or {}),
            })

    # read-only: exact always; preloaded/template only for text that already ends like a finished sentence
    hit = memory.lookup(text_en, job.context, chain=looks_complete(text_en)) if memory else None
    if hit:
        draft(hit.vi, hit.tier, hit.meta)
        note("spec_completed", tier=hit.tier)
        return

    try:
        result = translate_stream(text_en, cfg.translation_model, lambda _t: None, cancel, context=job.context)
        if result:
            draft(result, "llm")
        note("spec_completed" if not cancel.is_set() else "spec_cancelled")
    except TranslationCancelled:
        note("spec_cancelled")
    except Exception as exc:
        if cancel.is_set():
            note("spec_cancelled")
        else:
            emit("translation_delayed", {"id": job.segment_id, "reason": f"speculative failed: {exc}"})
