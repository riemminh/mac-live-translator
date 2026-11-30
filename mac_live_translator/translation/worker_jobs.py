"""Execution handlers for streaming fragment and reconciliation jobs."""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Callable

from mac_live_translator.config import Config
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.normalize import normalize
from mac_live_translator.translation.cancel import CancelAny
from mac_live_translator.translation.failure import fail_fragment
from mac_live_translator.pipeline.metrics import text_hash, trace
from mac_live_translator.translation.models import Fragment, Segment
from mac_live_translator.translation.envit5 import StaleResult, TranslationCancelled, translate_stream
from mac_live_translator.translation.reconcile import check_should_reconcile, maybe_finalize
from mac_live_translator.translation.reconcile_job import execute_reconcile_job  # noqa: F401 (re-export)
from mac_live_translator.translation.scheduler import TranslationScheduler


def execute_fragment_job(
    cfg: Config,
    scheduler: TranslationScheduler,
    seg: Segment,
    frag: Fragment,
    emit: Callable[[str, dict], None],
    stop: threading.Event,
    dropped: dict[str, int],
    recent_final_en: deque[str],
    speech_pipe: object = None,
    memory: TranslationMemory | None = None,
) -> None:
    """Translate an incremental stable fragment and emit streaming partial updates."""
    now = time.monotonic()
    with scheduler.cv:
        if frag not in seg.fragments or seg.finished:
            dropped["translation"] += 1
            return
        frag.dequeued_at = now
        frag.status = "translating"
        frag.mem_gen = memory.generation if memory else 0
    text_en = " ".join(frag.english)
    # Preloaded/template only when this fragment IS the whole final sentence; a mid-sentence fragment is exact-only.
    whole = seg.final_english is not None and normalize(seg.final_english) == normalize(text_en)
    hit = memory.lookup(text_en, frag.context, chain=whole) if memory else None  # a hit means no LLM call
    if hit:
        frag.tier, frag.tier_meta = hit.tier, hit.meta
    trace(emit, seg, "dequeued", fragment_id=frag.id, wait=now - frag.queued_at)

    last_update = 0.0

    def request_start() -> None:
        frag.request_start_at = time.monotonic()
        trace(emit, seg, "translate_request_start", fragment_id=frag.id, wait=frag.request_start_at - frag.dequeued_at,
              text_hash=text_hash(text_en))

    def token(text: str) -> None:
        nonlocal last_update
        t_now = time.monotonic()
        with scheduler.cv:
            if frag not in seg.fragments or frag.cancel.is_set() or stop.is_set():
                return
            first = seg.first_vi_token_received_at is None
            if first:
                seg.first_vi_token_received_at = t_now
            if not frag.first_token_at:
                frag.first_token_at = t_now
            prev_vi = " ".join(item.vietnamese for item in seg.fragments if item is not frag and item.status == "done")
            revision = seg.revision
            if first:
                trace(emit, seg, "first_token_received", fragment_id=frag.id)
            if first or t_now - last_update >= 0.05:
                preview = " ".join(part for part in (prev_vi, text) if part).strip()
                emit("vietnamese_partial", {  # under the lock: a just-invalidated fragment shows nothing
                    "id": seg.id,
                    "fragment_id": frag.id,
                    "text": preview,
                    "status": "stable",
                    "is_draft": False,
                    "is_speculative": False,
                    "revision": revision,
                    "latency": t_now - seg.started,
                    "received_at": t_now,
                    "is_filler": seg.is_filler,
                })
                last_update = t_now

    req_start = time.monotonic()
    try:
        result = hit.vi if hit else translate_stream(
            " ".join(frag.english),
            cfg.translation_model,
            token,
            CancelAny(stop, frag.cancel),
            on_request_start=request_start,
            on_stats=lambda stats: emit("ollama_stats", {
                "id": seg.id,
                "fragment_id": frag.id,
                "load_ms": stats.get("load_duration", 0) / 1_000_000,
                "prompt_ms": stats.get("prompt_eval_duration", 0) / 1_000_000,
                "eval_ms": stats.get("eval_duration", 0) / 1_000_000,
                "prompt_eval_count": stats.get("prompt_eval_count", 0),
                "eval_count": stats.get("eval_count", 0),
                "text_hash": text_hash(text_en),
            }),
            context=frag.context,
        )
    except StaleResult:
        dropped["translation"] += 1
        trace(emit, seg, "stale_discarded", fragment_id=frag.id)  # CT2 cannot be interrupted: result dropped
        return
    except TranslationCancelled:
        dropped["translation"] += 1
        return
    except Exception as exc:
        with scheduler.cv:
            stale = stop.is_set() or frag.cancel.is_set() or frag not in seg.fragments
        if stale:  # a cancelled/stale fragment may fail while closing: that must not skip the live segment
            dropped["translation"] += 1
            return
        fail_fragment(scheduler, seg, frag, exc, emit, dropped)
        return
    done_time = time.monotonic()
    frag.done_at = done_time

    with scheduler.cv:
        if frag not in seg.fragments or stop.is_set() or frag.cancel.is_set() or seg.finished:
            dropped["translation"] += 1
            trace(emit, seg, "stale_discarded", fragment_id=frag.id)  # backend ignored the cancel: result not shown
            return
        scheduler.failures = 0
        frag.vietnamese = result
        frag.status = "done"
        preview = " ".join(item.vietnamese for item in seg.fragments if item.vietnamese)
        revision = seg.revision
        # Commit and emit under the same lock that invalidate_from/stop use: the validity check
        # above and these two effects are atomic, so an invalidated fragment never reaches memory
        # or the UI. Lock order is always scheduler.cv -> memory lock / emitter lock.
        if memory and not hit:
            memory.commit(" ".join(frag.english), result, frag.context, "fragment", frag.mem_gen)
        emit("vietnamese_partial", {
            "id": seg.id,
            "fragment_id": frag.id,
            "text": preview.strip(),
            "status": "stable",
            "is_draft": False,
            "is_speculative": False,
            "revision": revision,
            "latency": (seg.first_vi_token_received_at or done_time) - seg.started,
            "received_at": done_time,
            "is_filler": seg.is_filler,
            "tier": frag.tier,
            **frag.tier_meta,
        })
    trace(emit, seg, "translation_done", fragment_id=frag.id, request_duration=done_time - (frag.request_start_at or req_start))
    if stop.is_set():
        return  # session stopped: no finalize, no reconcile, no memory commit

    with scheduler.cv:
        all_done = (
            seg.final_english is not None
            and seg.fragments
            and all(f.status == "done" for f in seg.fragments)
            and not seg.finished
        )
        should_reconcile = all_done and check_should_reconcile(seg)

    if should_reconcile:
        with scheduler.cv:
            if not seg.reconciled and not seg.finished and not any(s is seg for s, _, _ in scheduler.low_jobs):
                scheduler.low_jobs.append((seg, seg.final_english, time.monotonic()))
                trace(emit, seg, "reconciliation_queued", queue_size=len(scheduler.low_jobs))
                scheduler.cv.notify()
    else:
        maybe_finalize(seg, scheduler, recent_final_en, emit, speech_pipe=speech_pipe, memory=memory, stop=stop)
