"""Translation consumer worker executing streaming fragment, speculative preview, and reconciliation jobs."""

from __future__ import annotations

import threading
from collections import deque
from typing import Callable

from mac_live_translator.config import Config
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.events import EVENT_ERROR
from mac_live_translator.pipeline.metrics import trace_id
from mac_live_translator.translation.scheduler import TranslationScheduler
from mac_live_translator.translation.speculative_worker import execute_speculative_job
from mac_live_translator.translation.envit5 import inference_observer
from mac_live_translator.translation.failure import FatalTranslationError
from mac_live_translator.translation.reconcile_job import execute_reconcile_job
from mac_live_translator.translation.worker_jobs import execute_fragment_job


def run_translation_worker(
    cfg: Config,
    scheduler: TranslationScheduler,
    emit: Callable[[str, dict], None],
    stop: threading.Event,
    dropped: dict[str, int],
    recent_final_en: deque[str],
    speech_pipe: object = None,
    memory: TranslationMemory | None = None,
) -> None:
    """Consume translation jobs: live fragment > speculative preview > reconcile (only while idle)."""
    while not stop.is_set():
        with scheduler.cv:
            # Sleep until a job is actually runnable. A reconcile job queued while someone is
            # speaking is not runnable, so the worker blocks here instead of spinning.
            job = scheduler.take_next(cfg.fast_preview)
            while job is None and not stop.is_set():
                scheduler.cv.wait(timeout=0.5)
                job = scheduler.take_next(cfg.fast_preview)
        if job is None:
            break
        kind, payload = job
        def observe(event: str, data: dict) -> None:
            emit(event, {**data, "job": kind})

        context = inference_observer.set(observe)
        try:
            if kind == "fragment":
                seg, frag = payload
                execute_fragment_job(cfg, scheduler, seg, frag, emit, stop, dropped, recent_final_en, speech_pipe, memory)
            elif kind == "speculative":
                try:
                    execute_speculative_job(cfg, scheduler, payload, emit, stop, memory)
                finally:
                    with scheduler.cv:
                        if scheduler.active_speculative_cancel is payload.cancel_event:
                            scheduler.active_speculative_cancel = None
            else:
                seg, rec_text = payload
                trace_id(emit, seg.id, "reconcile_dequeued", queue_age=scheduler.reconcile_age)
                execute_reconcile_job(cfg, scheduler, seg, rec_text, emit, recent_final_en, speech_pipe, memory, stop)
        except FatalTranslationError:
            raise
        except Exception as exc:  # one bad job must not kill the session silently
            dropped["translation"] += 1
            emit(EVENT_ERROR, {"text": f"translation job failed: {exc}", "fatal": False})
        finally:
            inference_observer.reset(context)
