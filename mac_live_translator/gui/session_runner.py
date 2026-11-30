"""Single owner of the live pipeline thread. Views never start audio; only this object does."""

from __future__ import annotations

import threading
from typing import Callable

from mac_live_translator.config import Config
from mac_live_translator.gui.event_drain import EventBuffer

RunFn = Callable[[Config, Callable[[str, dict], None], threading.Event, int], None]


def default_run(cfg: Config, emit: Callable[[str, dict], None], stop: threading.Event, session_id: int) -> None:
    from mac_live_translator.pipeline.live import run  # lazy: keeps import of the window light

    run(cfg, emit, stop, session_id)


class SessionRunner:
    """Runs one pipeline at a time. `start` returns the new session id, or None while a run is alive."""

    def __init__(self, run_fn: RunFn = default_run) -> None:
        self.buffer = EventBuffer()
        self.session_id = 0
        self.starts = 0  # number of pipeline threads ever started (tests assert it stays 1 across view switches)
        self._run_fn = run_fn
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, make_config: Callable[[], Config]) -> int | None:
        if self.alive:
            self.join(0.2)  # 'stopped' is posted just before the thread exits
        if self.alive:
            return None
        self.session_id += 1
        self.starts += 1
        sid, stop = self.session_id, threading.Event()  # captured: a later start must not change them
        self._stop = stop

        def post(kind: str, data: dict) -> None:
            self.buffer.put(kind, data)

        def work() -> None:
            try:
                self._run_fn(make_config(), post, stop, sid)
            except Exception as exc:  # fatal: the window shows it until restart
                post("error", {"text": str(exc), "fatal": True, "session": sid})
            finally:
                post("stopped", {"session": sid})

        self._thread = threading.Thread(target=work, daemon=True, name=f"pipeline-{sid}")
        self._thread.start()
        return sid

    def stop(self) -> None:
        self._stop.set()

    def join(self, timeout: float = 2.0) -> None:
        if self._thread is not None:
            self._thread.join(timeout)
