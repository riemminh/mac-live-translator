"""Opt-in persistent memory: bounded RAM index in front of a SQLite store written in the background."""

from __future__ import annotations

import threading
from typing import Callable

from mac_live_translator.memory.entry import POLICY_VERSION, Entry, Key
from mac_live_translator.memory.session import LruMemory
from mac_live_translator.memory.store import Store
from mac_live_translator.memory.writer import Writer

DEFAULT_INDEX_CAP = 10_000


class PersistentMemory:
    """Lookups read only the RAM index (no disk I/O). Writes are queued to the writer thread."""

    def __init__(self, path: str, model: str, on_error: Callable[[str], None],
                 index_cap: int = DEFAULT_INDEX_CAP, src: str = "en", tgt: str = "vi") -> None:
        self.model, self.src, self.tgt, self.index_cap = model, src, tgt, index_cap
        self._index = LruMemory(index_cap)
        self._gen = 0
        self._enabled = True
        self._lock = threading.Lock()
        self._writer = Writer(path, self._load, lambda: self._gen, on_error)
        self._writer.start()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def _load(self, store: Store) -> None:
        with self._lock:
            gen = self._gen
        entries = store.load(self.src, self.tgt, POLICY_VERSION, self.model, self.index_cap)
        with self._lock:
            if self._enabled and gen == self._gen:  # skip if disabled or cleared while loading
                for entry in entries:
                    self._index.put(entry)

    def get(self, key: Key) -> Entry | None:
        return self._index.get(key) if self._enabled else None

    def put(self, entry: Entry, gen: int) -> bool:
        """Index and queue one entry. gen is the memory generation the caller captured at job start."""
        with self._lock:
            if not self._enabled or gen != self._gen:
                return False
            self._index.put(entry)
        return self._writer.put(entry, gen)

    @property
    def generation(self) -> int:
        return self._gen

    def clear(self) -> int:
        """Forget everything: bump the generation (drops queued older writes), empty RAM, mark rows deleted."""
        with self._lock:
            self._gen += 1
            self._index.clear()
            gen = self._gen
        return int(self._writer.clear(gen))

    def disable(self) -> None:
        """Stop all reads and writes and purge the RAM index. Rows already on disk stay until clear()."""
        with self._lock:
            self._enabled = False
            self._gen += 1
            self._index.clear()

    def stop(self) -> None:
        """Flush pending writes (best effort, bounded wait) and end the writer thread."""
        self._writer.stop()
