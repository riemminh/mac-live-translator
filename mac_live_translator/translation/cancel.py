"""Cancellation token that is set when any of several events is set."""

from __future__ import annotations

import threading


class CancelAny:
    """Read-only view over several events, e.g. session stop and one fragment's cancel."""

    def __init__(self, *events: threading.Event) -> None:
        self.events = events

    def is_set(self) -> bool:
        return any(event.is_set() for event in self.events)


class SegmentCancel:
    """Cancel view of one segment's reconcile job: set once the segment is finished or cancelled."""

    def __init__(self, seg: object) -> None:
        self.seg = seg

    def is_set(self) -> bool:
        return bool(getattr(self.seg, "finished", False) or getattr(self.seg, "cancelled", False))


def job_cancel(stop: threading.Event, *own: object) -> CancelAny:
    """Token for a speculative or reconcile job: session stop OR the job's own cancel.

    Pass it to translate_stream so the stream is checked on every line. Accepts Events or
    anything with is_set().
    """
    return CancelAny(stop, *own)  # type: ignore[arg-type]
