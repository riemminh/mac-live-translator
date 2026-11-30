"""Ordered, bounded event buffer between the pipeline threads and the GUI thread.

Draft events (partials, traces) with the same key replace each other; the newest one moves to the
end, so it is never applied before an earlier-arrived final/cancel of its segment. Only drafts are
ever dropped (oldest first, when more than `max_drafts` are queued). Revision is coalesced but kept. Every other event is critical:
final, error, warning, status, stopped, cancelled. Critical events are never dropped. Past
`max_critical` queued they are still kept, `overflow_critical` counts them and one visible
`buffer_overflow` warning event is queued per overflow episode.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Any

# kind -> key fields. Events of the same kind, session and key keep only the newest one.
COALESCE: dict[str, tuple[str, ...]] = {
    "english_partial": ("id",), "vietnamese_partial": ("id",), "translation_revision": ("id",),
    "trace": ("id",), "coverage": (), "health": (), "ollama_stats": (),
}
KEEP = {"health", "translation_revision"}  # coalesced (latest wins) but never evicted: a lost revision leaves stale text
MAX_DRAFTS = 256
MAX_CRITICAL = 5000  # shortcut: soft cap, only raises the overflow warning; upgrade to blocking put if it ever fires


class EventBuffer:
    """Thread-safe. `put` may be called from any thread, `drain` from the GUI thread."""

    def __init__(self, max_drafts: int = MAX_DRAFTS, max_critical: int = MAX_CRITICAL) -> None:
        self._items: OrderedDict[Any, tuple[str, dict[str, Any]]] = OrderedDict()
        self._lock = threading.Lock()
        self._seq = 0
        self._drafts = 0
        self._crit = 0
        self._max_drafts, self._max_critical = max_drafts, max_critical
        self._overflowing = False
        self.dropped_drafts = 0
        self.coalesced = 0
        self.overflow_critical = 0

    def put(self, kind: str, data: dict[str, Any]) -> None:
        fields = COALESCE.get(kind)
        with self._lock:
            if fields is None:
                self._put_critical(kind, data)
                return
            key = (kind, data.get("session"), *(data.get(f) for f in fields))
            if key in self._items:
                del self._items[key]  # re-insert at the end: the newest draft follows every earlier critical event
                self.coalesced += 1
            elif kind not in KEEP:
                self._drafts += 1
            self._items[key] = (kind, data)
            while self._drafts > self._max_drafts and self._drop_oldest_draft():
                pass

    def _put_critical(self, kind: str, data: dict[str, Any]) -> None:
        if self._crit >= self._max_critical:
            self.overflow_critical += 1
            if not self._overflowing:
                self._overflowing = True
                warn: dict[str, Any] = {"limit": self._max_critical}
                if data.get("session") is not None:
                    warn["session"] = data["session"]  # a missing key means "current session" in UiState
                self._add_critical("buffer_overflow", warn)
        self._add_critical(kind, data)

    def _add_critical(self, kind: str, data: dict[str, Any]) -> None:
        self._seq += 1
        self._crit += 1
        self._items[("r", self._seq)] = (kind, data)

    def _drop_oldest_draft(self) -> bool:
        for key, (kind, _) in self._items.items():
            if key[0] != "r" and kind not in KEEP:
                del self._items[key]
                self._drafts -= 1
                self.dropped_drafts += 1
                return True
        return False

    def drain(self, limit: int = 200) -> list[tuple[str, dict[str, Any]]]:
        """Remove and return up to `limit` events in arrival order."""
        out: list[tuple[str, dict[str, Any]]] = []
        with self._lock:
            while self._items and len(out) < limit:
                key, item = self._items.popitem(last=False)
                if key[0] == "r":
                    self._crit -= 1
                elif item[0] not in KEEP:
                    self._drafts -= 1
                out.append(item)
            if self._overflowing and self._crit < self._max_critical // 2:
                self._overflowing = False
        return out

    def counters(self) -> dict[str, int | bool]:
        """For the Debug drawer: dropped_drafts, coalesced, overflow_critical, queued, queued_critical, overflowing."""
        with self._lock:
            return {
                "dropped_drafts": self.dropped_drafts, "events_dropped": self.dropped_drafts, "coalesced": self.coalesced,
                "overflow_critical": self.overflow_critical, "queued": len(self._items),
                "queued_critical": self._crit, "overflowing": self._overflowing,
            }

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)
