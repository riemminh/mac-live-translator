"""Per-session event gate: stamps session id and timestamp, and drops events after the session closed."""

from __future__ import annotations

import threading
import time
from typing import Callable


class SessionEmitter:
    """Wraps the UI emit callback for one pipeline session.

    Every event gets `session` and `ts` (monotonic seconds). After close(), events from
    threads that outlived the session are dropped, so they cannot reach a newer session.
    """

    def __init__(self, emit: Callable[[str, dict], None], session_id: int,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._emit = emit
        self.session_id = session_id
        self._clock = clock
        self._closed = False
        self._lock = threading.Lock()

    def __call__(self, kind: str, data: dict) -> None:
        with self._lock:
            if self._closed:
                return
            self._emit(kind, {**data, "session": self.session_id, "ts": data.get("ts", self._clock())})

    def close(self) -> None:
        with self._lock:
            self._closed = True
