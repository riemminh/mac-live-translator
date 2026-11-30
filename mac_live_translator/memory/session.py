"""Bounded LRU exact cache held in RAM."""

from __future__ import annotations

import threading
from collections import OrderedDict

from mac_live_translator.memory.entry import USER_VERIFIED, Entry, Key, replaces

DEFAULT_CAP = 2000


class LruMemory:
    """Thread-safe LRU keyed by Key. Never lets a lower verification level replace a higher one."""

    def __init__(self, cap: int = DEFAULT_CAP) -> None:
        self.cap = max(1, cap)
        self._items: OrderedDict[Key, Entry] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: Key) -> Entry | None:
        with self._lock:
            entry = self._items.get(key)
            if entry is not None:
                self._items.move_to_end(key)
                entry.hits += 1
            return entry

    def put(self, entry: Entry, replace_existing: bool = False) -> bool:
        """Store entry. Returns False when an equal or better entry already exists."""
        with self._lock:
            old = self._items.get(entry.key)
            if old is not None and not replace_existing and not replaces(entry.level, old.level):
                self._items.move_to_end(entry.key)
                return False
            self._items[entry.key] = entry
            self._items.move_to_end(entry.key)
            while len(self._items) > self.cap:
                self._evict()
            return True

    def _evict(self) -> None:
        """Drop the oldest entry that is not user_verified; the oldest verified one only if all are."""
        for key, old in self._items.items():
            if old.level != USER_VERIFIED:
                del self._items[key]
                return
        self._items.popitem(last=False)

    def delete(self, key: Key) -> None:
        with self._lock:
            self._items.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def entries(self) -> list[Entry]:
        with self._lock:
            return list(self._items.values())

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)
