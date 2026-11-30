"""Bounded, coalescing event buffer between the pipeline threads and the GUI thread.

Draft events (partials, traces, health) with the same key replace each other in place.
Every other event (final, status, error, stopped, ...) is kept in order and never dropped.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Any

# kind -> key fields. Events of the same kind and key keep only the newest one.
COALESCE: dict[str, tuple[str, ...]] = {
    "english_partial": ("id",), "vietnamese_partial": ("id",), "translation_revision": ("id",),
    "trace": ("id",), "coverage": (), "health": (), "ollama_stats": (),
}
MAX_DRAFTS = 256  # shortcut: fixed cap; the oldest draft is dropped first, reliable events never


class EventBuffer:
    """Thread-safe producer/consumer buffer. `put` is called from any thread, `drain` from the GUI thread."""

    def __init__(self, max_drafts: int = MAX_DRAFTS) -> None:
        self._items: OrderedDict[Any, tuple[str, dict[str, Any]]] = OrderedDict()
        self._lock = threading.Lock()
        self._seq = 0
        self._drafts = 0
        self._max_drafts = max_drafts

    def put(self, kind: str, data: dict[str, Any]) -> None:
        fields = COALESCE.get(kind)
        with self._lock:
            if fields is None:
                self._seq += 1
                self._items[("r", self._seq)] = (kind, data)
                return
            key = (kind, data.get("session"), *(data.get(f) for f in fields))
            if key not in self._items:
                self._drafts += 1
            self._items[key] = (kind, data)
            if self._drafts > self._max_drafts:
                self._drop_oldest_draft()

    def _drop_oldest_draft(self) -> None:
        for key in self._items:
            if key[0] != "r":
                del self._items[key]
                self._drafts -= 1
                return

    def drain(self, limit: int = 200) -> list[tuple[str, dict[str, Any]]]:
        """Remove and return up to `limit` events in arrival order."""
        out: list[tuple[str, dict[str, Any]]] = []
        with self._lock:
            while self._items and len(out) < limit:
                key, item = self._items.popitem(last=False)
                if key[0] != "r":
                    self._drafts -= 1
                out.append(item)
        return out

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)
