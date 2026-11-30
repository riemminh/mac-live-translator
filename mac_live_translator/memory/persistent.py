"""Opt-in persistent memory: bounded RAM index in front of a SQLite store written in the background."""

from __future__ import annotations

import threading
from contextlib import AbstractContextManager, nullcontext
from dataclasses import replace
from typing import Callable

from concurrent.futures import Future

from mac_live_translator.memory.entry import USER_VERIFIED, Entry, Key
from mac_live_translator.memory.session import LruMemory
from mac_live_translator.memory.store import Store
from mac_live_translator.memory.versioning import namespace_policy
from mac_live_translator.memory.writer import Writer

DEFAULT_INDEX_CAP = 10_000


class PersistentMemory:
    """Lookups read only the RAM index (no disk I/O). Writes are queued to the writer thread."""

    def __init__(self, path: str, model: str, on_error: Callable[[str], None],
                 index_cap: int = DEFAULT_INDEX_CAP, src: str = "en", tgt: str = "vi",
                 allow_unverified: bool = False, policy: int | None = None) -> None:
        self.policy = namespace_policy(None, None) if policy is None else policy  # cache namespace: rows of other namespaces are never loaded
        self.model, self.src, self.tgt, self.index_cap = model, src, tgt, index_cap
        self.allow_unverified = allow_unverified  # False: only user_verified rows are written, loaded or reused
        self._index = LruMemory(index_cap)
        self._gen = self._write_gen = 0
        self._enabled = True
        self._lock = threading.Lock()
        self._writer = Writer(path, self._load, lambda: self._write_gen, on_error, self._index_saved)
        self._writer.start()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def _load(self, store: Store) -> None:
        index = self._read_index(store)
        with self._lock:
            if self._enabled:
                self._index = index

    def _read_index(self, store: Store) -> LruMemory:
        entries = store.load(self.src, self.tgt, self.policy, self.model, self.index_cap,
                             verified_only=not self.allow_unverified)  # unverified legacy rows stay on disk, unused
        index = LruMemory(self.index_cap)
        for entry in entries:
            index.put(entry)
        return index

    def _index_saved(self, entries: list[Entry], gen: int) -> None:
        with self._lock:
            if self._enabled and gen == self._write_gen:
                for entry in entries:
                    self._index.put(replace(entry))

    def submit(self, operation: Callable[[Store], object]) -> Future:
        def apply(store: Store) -> object:
            if not self.enabled:
                raise RuntimeError("Persistent Memory is disabled")
            return operation(store)
        return self._writer.submit(apply)

    def change(self, key: Key | None, replacement: Entry | None = None, *,
               publish: Callable[[set[Key]], None] | None = None,
               lock: AbstractContextManager | None = None) -> Future:
        def apply(store: Store) -> int:
            rows = store.clear() if key is None else 0
            if key is not None:
                store.change(key, replacement)
            with lock if lock is not None else nullcontext():
                with self._lock:
                    changed = set() if key is None else {key}
                    if key is None:
                        self._index.clear()
                    else:
                        self._index.delete(key)
                    if self._enabled and replacement is not None:
                        self._index.put(replacement)
                if publish is not None:
                    publish(changed)
            return rows
        with self._lock:
            self._gen += 1  # deny late producers; already queued writes precede the transaction in FIFO
            return self.submit(apply)

    def entries(self) -> Future:
        def load(store: Store) -> list[Entry]:
            rows = store.load(self.src, self.tgt, self.policy, self.model, -1,
                              verified_only=not self.allow_unverified)
            hits = {entry.key: entry.hits for entry in self._index.entries()}
            unique: dict[Key, Entry] = {}
            for entry in rows:
                unique.setdefault(entry.key, replace(entry, hits=hits.get(entry.key, entry.hits)))
            return list(unique.values())
        return self.submit(load)

    def save_import(self, rows: list[Entry], publish: Callable[[set[Key]], None],
                    lock: AbstractContextManager) -> Future:
        def save(store: Store) -> int:
            added = store.import_verified(rows)
            index = LruMemory(self.index_cap)
            for entry in self._index.entries():
                index.put(entry)
            for entry in rows:
                if entry.key in added:
                    index.put(entry)
            with lock:
                with self._lock:
                    if self._enabled:
                        self._index = index
                publish(added)
            return len(added)
        with self._lock:
            self._gen += 1
            return self.submit(save)

    def _usable(self, entry: Entry) -> bool:
        return self.allow_unverified or entry.level == USER_VERIFIED

    def get(self, key: Key) -> Entry | None:
        entry = self._index.get(key) if self._enabled else None
        return entry if entry is not None and self._usable(entry) else None

    def put(self, entry: Entry, gen: int) -> bool:
        """Index and queue one entry. gen is the memory generation the caller captured at job start."""
        with self._lock:
            if not self._enabled or gen != self._gen or not self._usable(entry):
                return False  # unverified entries are session-only unless allow_unverified
            return self._writer.put(entry, self._write_gen)

    @property
    def generation(self) -> int:
        return self._gen

    def clear(self) -> int:
        """Fence queued writes, then clear SQLite and publish the successful change."""
        result = self.change(None)
        return int(not result.done() or result.exception() is None)

    def disable(self) -> None:
        """Stop all reads and writes and purge the RAM index. Rows already on disk stay until clear()."""
        with self._lock:
            self._enabled = False
            self._gen += 1
            self._write_gen += 1
            self._index.clear()

    def stop(self, timeout: float | None = 3.0) -> None:
        """Flush pending writes (best effort, bounded wait) and end the writer thread."""
        self._writer.stop(timeout)
