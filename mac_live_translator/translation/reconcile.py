"""Selective reconciliation and final translation assembly."""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import TYPE_CHECKING, Callable

from mac_live_translator.asr.stability import key
from mac_live_translator.memory.chain import combine_tiers
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.pipeline.metrics import trace
from mac_live_translator.translation.models import Segment
from mac_live_translator.translation.policy import is_risky_boundary
from mac_live_translator.translation.reconcile_stitch import stitch

if TYPE_CHECKING:
    from mac_live_translator.translation.scheduler import TranslationScheduler


def check_should_reconcile(seg: Segment) -> bool:
    """Determine whether multi-fragment segment contains risky boundaries requiring retranslation."""
    if len(seg.fragments) <= 1 or seg.reconciled or seg.is_filler:
        return False
    for i in range(len(seg.fragments) - 1):
        if is_risky_boundary(seg.fragments[i].english, seg.fragments[i + 1].english):
            return True
    return False


def source_covered(seg: Segment) -> bool:
    """True when the fragments, in order, cover exactly every source word of the final English.

    No gap, no overlap, no reordering. Punctuation and case are ignored (same key as ASR stability).
    """
    if seg.final_english is None:
        return False
    spans = [key(w) for frag in seg.fragments for w in frag.english]
    return spans == [key(w) for w in seg.final_english.split()]


def maybe_finalize(
    seg: Segment,
    scheduler: TranslationScheduler,
    recent_final_en: deque[str],
    emit: Callable[[str, dict], None],
    reconciled_text: str | None = None,
    speech_pipe: object = None,
    memory: TranslationMemory | None = None,
    tier: str = "llm",
    stop: threading.Event | None = None,
    tier_meta: dict | None = None,
) -> None:
    """Finalize a completed segment and emit coverage and final Vietnamese subtitle events."""
    with scheduler.cv:
        if (stop is not None and stop.is_set()) or seg.cancelled:
            return  # stopped or cancelled: no final, no commit
        if (
            seg.finished
            or seg.final_english is None
            or not seg.fragments
            or any(frag.status != "done" for frag in seg.fragments)
        ):
            return
        seg.finished = True
        result = reconciled_text if reconciled_text is not None else stitch([f.vietnamese for f in seg.fragments], seg.final_english)
        revision = seg.revision
        first_received = seg.first_vi_token_received_at
        covered = len(scheduler.committed_words(seg))
        total = len(seg.final_english.split())
        complete = source_covered(seg)
        fragments_count = len(seg.fragments)
        corrections = seg.corrections
        is_fill = seg.is_filler
        if seg.final_english and not is_fill:
            recent_final_en.append(seg.final_english)
        hit, meta = None, dict(tier_meta or {})
        if reconciled_text is None and memory is not None and not is_fill:
            hit = memory.lookup(seg.final_english, seg.fragments[0].context, ("full",))  # exact first
            if hit:
                result, tier, meta = hit.vi, hit.tier, hit.meta
        if reconciled_text is None and hit is None:
            tier = combine_tiers({f.tier for f in seg.fragments})
            meta = next((f.tier_meta for f in seg.fragments if f.tier == tier and f.tier_meta), {})
        # Model output is judged here; cache/template tiers were already judged when they were stored.
        # A stitched result (2+ fragments joined, any tier) is judged too: stitching can repeat or lose words.
        stitched = reconciled_text is None and hit is None and fragments_count > 1
        invalid = check_quality(seg.final_english, result) if result and (tier == "llm" or stitched) and not is_fill else None
        gens = {f.mem_gen for f in seg.fragments}
        # Full cache only for ONE whole-sentence LLM translation (reconcile pass or single fragment):
        # 2+ stitched fragment translations are never committed as "full" (stitching can repeat/lose words).
        whole = reconciled_text is not None or fragments_count == 1
        commit = memory is not None and tier == "llm" and not is_fill and complete and not invalid and len(gens) == 1 and whole
        context = seg.fragments[0].context
        english = seg.final_english

    if result and (not complete or invalid):  # explicit event first; the flagged final is never shown as success
        emit("translation_incomplete", {
            "id": seg.id, "revision": revision, "covered": covered, "total": total,
            "text": result, "is_filler": is_fill, "reason": invalid or "source not covered",
        })
    if result:
        trace(emit, seg, "final_vi")
        emit("coverage_final", {
            "id": seg.id,
            "english_words": total,
            "covered_words": covered,
            "fragments": fragments_count,
            "revisions": corrections,
        })
        emit("vietnamese_final", {
            "id": seg.id,
            "text": result,
            "revision": revision,
            "first_token_received_latency": (first_received - seg.started) if first_received else None,
            "first_token_latency": (first_received - seg.started) if first_received else None,
            "latency": time.monotonic() - seg.started,
            "is_filler": is_fill,
            "tier": tier,
            **meta,
            "incomplete": not complete or bool(invalid),
        })
        if commit:  # re-check under the lock stop/invalidate hold, then commit: no gap in between
            with scheduler.cv:
                live = not (stop is not None and stop.is_set()) and not seg.cancelled
                if live and source_covered(seg) and {f.mem_gen for f in seg.fragments} == gens:
                    memory.commit(english, result, context, "full", next(iter(gens)))
