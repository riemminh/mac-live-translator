"""Cancellation token that is set when any of several events is set."""

from __future__ import annotations

import threading


class CancelAny:
    """Read-only view over several events, e.g. session stop and one fragment's cancel."""

    def __init__(self, *events: threading.Event) -> None:
        self.events = events

    def is_set(self) -> bool:
        return any(event.is_set() for event in self.events)
