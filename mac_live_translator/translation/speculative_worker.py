"""Worker routine for streaming speculative preview translation (provisional only, never stored)."""

from __future__ import annotations

import threading
import time
from typing import Callable

from mac_live_translator.config import Config
from mac_live_translator.memory.chain import looks_complete
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.pipeline.metrics import text_hash, trace_id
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
    info = {"text_hash": text_hash(text_en), "queue_age": time.monotonic() - job.created_at}
    if cancel.is_set():
        return  # never started: no work wasted, nothing emitted (also after Stop)

    def note(stage: str, **extra: object) -> None:
        if not stop.is_set():  # after Stop nothing is emitted
            trace_id(emit, job.segment_id, stage, **info, **extra)

    # shortcut: one outcome trace per started draft (spec_started = completed + cancelled), so Stop emits nothing
    last_update = 0.0

    def draft(text: str, tier: str, meta: dict | None = None) -> None:
        with scheduler.cv:
            if cancel.is_set():
                return
            emit("vietnamese_partial", {
                "id": job.segment_id,
                "text": text.strip(),
                "status": "draft",
                "is_draft": True,
                "is_speculative": True,
                "revision": job.revision,
                "received_at": time.monotonic(),
                "tier": tier,
                **(meta or {}),
            })

    # read-only: exact always; preloaded/template only for text that already ends like a finished sentence
    hit = memory.lookup(text_en, job.context, chain=looks_complete(text_en)) if memory else None
    if hit:
        draft(hit.vi, hit.tier, hit.meta)
        note("spec_completed", tier=hit.tier)
        return

    def token(text: str) -> None:
        nonlocal last_update
        now = time.monotonic()
        if now - last_update >= 0.06:
            draft(text, "llm")
            last_update = now

    try:
        result = translate_stream(text_en, cfg.translation_model, token, cancel, context=job.context)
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
