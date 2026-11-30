"""One background thread owns the SQLite connection and serializes all store operations."""

from __future__ import annotations

import queue
import threading
from concurrent.futures import Future
from typing import Callable

from mac_live_translator.memory.entry import Entry
from mac_live_translator.memory.store import Store

QUEUE_MAX = 1000


class Writer:
    """Bounded queue plus one thread. Producers never block: a full queue drops the write and reports it."""

    def __init__(self, path: str, load: Callable[[Store], None], generation: Callable[[], int],
                 on_error: Callable[[str], None], saved: Callable[[list[Entry], int], None] | None = None) -> None:
        self._path, self._load, self._generation, self._on_error = path, load, generation, on_error
        self._saved = saved
        self._state = threading.Lock()
        self._closing = False
        self._slots = threading.BoundedSemaphore(QUEUE_MAX)
        self._failing: set[str] = set()
        self._queue: queue.Queue[tuple] = queue.Queue()
        self._thread = threading.Thread(target=self._run, name="memory-writer", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def put(self, entry: Entry, gen: int) -> bool:
        if not self._slots.acquire(blocking=False):
            self._report("queue", "memory write queue is full; entry not saved")
            return False
        if self._offer(("put", entry, gen)):
            self._recover("queue")
            return True
        self._slots.release()
        return False

    def submit(self, operation: Callable[[Store], object]) -> Future:
        result = Future()
        if not self._offer(("task", (operation, result), 0)):
            result.set_exception(RuntimeError("Memory writer is closed"))
        return result

    def _offer(self, op: tuple) -> bool:
        with self._state:
            if self._closing:
                return False
            self._queue.put_nowait(op)
            return True

    def _report(self, state: str, msg: str) -> None:
        """Emit one error per failure state until it recovers."""
        if state not in self._failing:
            self._failing.add(state)
            self._on_error(msg)

    def _recover(self, state: str) -> None:
        self._failing.discard(state)

    def stop(self, timeout: float | None = 3.0) -> None:
        """Flush queued writes and end the thread. Never waits longer than timeout."""
        with self._state:
            if not self._closing:
                self._closing = True
                self._queue.put_nowait(("stop", None, 0))
        if self._thread.is_alive():
            self._thread.join(timeout)

    def _run(self) -> None:
        store: Store | None = None
        try:
            store = Store(self._path)
            self._load(store)
        except Exception as exc:
            if store is not None:
                store.close()
                store = None
            self._report("db", f"memory database unavailable: {exc}")
        try:
            while True:
                op = self._queue.get()
                if op[0] == "stop":
                    break
                if op[0] == "put":
                    self._slots.release()
                self._apply(store, [op])
        finally:
            if store is not None:
                store.close()

    def _apply(self, store: Store | None, ops: list[tuple]) -> None:
        for kind, value, gen in ops:
            if kind == "task":
                operation, result = value
                try:
                    if store is None:
                        raise RuntimeError("Memory database unavailable")
                    result.set_result(operation(store))
                except Exception as exc:
                    result.set_exception(exc)
                    self._report("db", f"memory database operation failed: {exc}")
            elif gen == self._generation() and store is not None:
                try:
                    changed = store.put_many([value])
                    if changed and self._saved:
                        self._saved([value], gen)
                    self._recover("db")
                except Exception as exc:
                    self._report("db", f"memory database write failed: {exc}")
