"""Scheduling bounds and ordering rules: final > fragment > draft, and reconcile cannot starve."""

from __future__ import annotations

from mac_live_translator.translation.models import Fragment, Segment

MAX_RECONCILE_WAIT = 6.0  # seconds a reconcile job may wait behind speech before it runs anyway
BACKLOG_WARN = 6  # queued jobs at which the UI is told translation is falling behind (hard stop is 16)


def pick_high_index(jobs: list[tuple[Segment, Fragment]]) -> int:
    """Index of the next live job: the first fragment of a finished sentence, else the oldest.

    A job is never taken ahead of an earlier job of the same segment (fragment order is kept).
    """
    seen: set[int] = set()
    for i, (seg, _) in enumerate(jobs):
        if seg.final_english is not None and seg.id not in seen:
            return i
        seen.add(seg.id)
    return 0


def reconcile_due(speaking: bool, waited: float) -> bool:
    """A reconcile job runs when nobody speaks, or after MAX_RECONCILE_WAIT (one request of delay at most)."""
    return not speaking or waited >= MAX_RECONCILE_WAIT
