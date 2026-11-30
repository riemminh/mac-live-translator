"""Failure handling for translation fragments."""

from __future__ import annotations

from typing import Callable

from mac_live_translator.translation.models import Fragment, Segment
from mac_live_translator.translation.scheduler import TranslationScheduler

MAX_CONSECUTIVE_FAILURES = 3


class FatalTranslationError(RuntimeError):
    """Repeated translation failures: the session must stop and show the error."""


def fail_fragment(
    scheduler: TranslationScheduler, seg: Segment, frag: Fragment, exc: Exception,
    emit: Callable[[str, dict], None], dropped: dict[str, int],
) -> None:
    """A fragment failed: skip its segment visibly (never a half sentence as final); stop after repeats."""
    with scheduler.cv:
        frag.status = "failed"
        already = seg.finished
        seg.finished = True  # no final for this segment, so it can never be finalized later
        seg.cancelled = True
        scheduler.cancel_fragments(seg.fragments)
        scheduler.failures += 1
        fatal = scheduler.failures >= MAX_CONSECUTIVE_FAILURES
    dropped["translation"] += 1
    if not already:
        emit("translation_skipped", {
            "id": seg.id, "fragment_id": frag.id, "revision": seg.revision, "reason": f"translation failed: {exc}",
        })
    if fatal:
        raise FatalTranslationError(f"Translation failed {MAX_CONSECUTIVE_FAILURES} times in a row: {exc}")
