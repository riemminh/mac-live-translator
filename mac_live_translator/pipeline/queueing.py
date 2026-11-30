"""Queue helper that must not lose a critical event."""

from __future__ import annotations

import queue


def put_making_room(events: queue.Queue, item: object, dropped: dict[str, int] | None = None) -> bool:
    """Put item; when full drop the oldest event. Retry once if another thread raced us. False if it never fit."""
    for _ in range(2):
        try:
            events.put_nowait(item)
            return True
        except queue.Full:
            try:
                events.get_nowait()
                if dropped is not None:
                    dropped["events"] = dropped.get("events", 0) + 1
            except queue.Empty:  # the consumer drained it meanwhile: the retry will fit
                pass
    return False
