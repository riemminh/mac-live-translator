"""Queue helper that must not lose a critical event."""

from __future__ import annotations

import queue

# Events that carry state the UI cannot recover: never evicted to make room.
CRITICAL = frozenset({
    "vietnamese_final", "english_final", "vietnamese_cancelled", "translation_revision",
    "translation_incomplete", "error", "stopped", "warning", "status",
})


def _is_critical(item: object) -> bool:
    return isinstance(item, tuple) and bool(item) and item[0] in CRITICAL


def put_making_room(events: queue.Queue, item: object, dropped: dict[str, int] | None = None) -> bool:
    """Put item; when full evict the oldest non-critical event (counted in dropped["events"]).

    Critical events (final, cancel, revision, error, stopped...) are never evicted: when the queue
    holds only those, the item is not queued and False is returned. False also if it never fit.
    """
    for _ in range(2):
        try:
            events.put_nowait(item)
            return True
        except queue.Full:
            with events.mutex:
                victim = next((i for i, x in enumerate(events.queue) if not _is_critical(x)), None)
                if victim is None:
                    if events.queue:
                        return False  # only critical events queued
                    continue  # the consumer drained it meanwhile: the retry will fit
                del events.queue[victim]
            if dropped is not None:
                dropped["events"] = dropped.get("events", 0) + 1
    return False
