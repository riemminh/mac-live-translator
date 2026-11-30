"""One background thread owning the SQLite connection: loads the RAM index, then writes batches."""

from __future__ import annotations

import queue
import threading
from typing import Callable

from mac_live_translator.memory.entry import Entry
from mac_live_translator.memory.store import Store

BATCH = 50
QUEUE_MAX = 1000


class Writer:
    """Bounded queue plus one thread. Producers never block: a full queue drops the write and reports it."""

    def __init__(self, path: str, load: Callable[[Store], None], generation: Callable[[], int],
                 on_error: Callable[[str], None]) -> None:
        self._path, self._load, self._generation, self._on_error = path, load, generation, on_error
        self._clear_requested = threading.Event()
        self._failing: set[str] = set()
        self._queue: queue.Queue[tuple] = queue.Queue(maxsize=QUEUE_MAX)
        self._thread = threading.Thread(target=self._run, name="memory-writer", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def put(self, entry: Entry, gen: int) -> bool:
        return self._offer(("put", entry, gen))

    def clear(self, gen: int) -> bool:
        """Request an SQL clear. A flag, so a full queue can never drop it; the queue item only wakes the thread."""
        self._clear_requested.set()
        try:
            self._queue.put_nowait(("clear", None, gen))
        except queue.Full:
            pass  # the thread is busy and checks the flag before its next batch
        return True

    def _offer(self, op: tuple) -> bool:
        try:
            self._queue.put_nowait(op)
            self._recover("queue")
            return True
        except queue.Full:
            self._report("queue", "memory write queue is full; entry not saved")
            return False

    def _report(self, state: str, msg: str) -> None:
        """Emit one error per failure state until it recovers."""
        if state not in self._failing:
            self._failing.add(state)
            self._on_error(msg)

    def _recover(self, state: str) -> None:
        self._failing.discard(state)

    def stop(self, timeout: float = 3.0) -> None:
        """Flush queued writes and end the thread. Never waits longer than timeout."""
        try:
            self._queue.put(("stop", None, 0), timeout=timeout)
        except queue.Full:
            return
        if self._thread.is_alive():
            self._thread.join(timeout)

    def _run(self) -> None:
        store: Store | None = None
        try:
            store = Store(self._path)
            self._load(store)
        except Exception as exc:
            self._report("db", f"memory database unavailable: {exc}")
        stopping = False
        while not stopping:
            ops = [self._queue.get()]
            while len(ops) < BATCH and not self._queue.empty():
                ops.append(self._queue.get_nowait())
            stopping = any(op[0] == "stop" for op in ops)
            if store is not None:
                self._apply(store, ops)
        if store is not None:
            store.close()

    def _apply(self, store: Store, ops: list[tuple]) -> None:
        """Run ops in order. A put from an older generation (before reset/clear) is dropped."""
        try:
            if self._clear_requested.is_set():  # first, so rows of the new generation survive
                store.clear()
                self._clear_requested.clear()
            store.put_many([e for kind, e, gen in ops if kind == "put" and gen == self._generation()])
            self._recover("db")
        except Exception as exc:
            self._report("db", f"memory database write failed: {exc}")
