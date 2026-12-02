"""Single owner of the live pipeline thread. Views never start audio; only this object does."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable

from mac_live_translator.config import Config
from mac_live_translator.gui.event_drain import EventBuffer
from mac_live_translator.gui.memory_workspace import MemoryWorkspace
from mac_live_translator.gui.state.captions import CaptionView
from mac_live_translator.pipeline.metrics import text_hash
from mac_live_translator.pipeline.session_logger import DEFAULT_LOG_DIR, SessionLogger

RunFn = Callable[[Config, Callable[[str, dict], None], threading.Event, int], None]


def default_run(cfg: Config, emit: Callable[[str, dict], None], stop: threading.Event, session_id: int, workspace: MemoryWorkspace | None = None) -> None:
    from mac_live_translator.pipeline.live import run  # lazy: keeps import of the window light

    run(cfg, emit, stop, session_id, workspace.session_memory if workspace else None)


class SessionRunner:
    """Runs one pipeline at a time. `start` returns the new session id, or None while a run is alive."""

    def __init__(self, run_fn: RunFn = default_run, log_dir: Path = DEFAULT_LOG_DIR) -> None:
        self.buffer = EventBuffer()
        self.memory = MemoryWorkspace()
        self.session_id = 0
        self.starts = 0  # number of pipeline threads ever started (tests assert it stays 1 across view switches)
        self._run_fn = run_fn
        self._log_dir = Path(log_dir)
        self.logger: SessionLogger | None = None
        self._last_caption: tuple | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, make_config: Callable[[], Config], session_logging: bool = False,
              include_transcripts: bool = False) -> int | None:
        if self.alive:
            self.join(0.2)  # 'stopped' is posted just before the thread exits
        if self.alive:
            return None
        self.close_logger()
        self.session_id += 1
        self.starts += 1
        sid, stop = self.session_id, threading.Event()  # captured: a later start must not change them
        self._stop = stop
        logger = SessionLogger(sid, self._log_dir, include_transcripts) if session_logging else None
        self.logger = logger
        self._last_caption = None

        def post(kind: str, data: dict) -> None:
            if logger is not None:
                logger.log_event(kind, data)
            self.buffer.put(kind, data)

        def work() -> None:
            try:
                cfg = make_config()
                if self._run_fn is default_run:
                    default_run(cfg, post, stop, sid, self.memory)
                else:
                    self._run_fn(cfg, post, stop, sid)
            except Exception as exc:  # fatal: the window shows it until restart
                post("error", {"text": str(exc), "fatal": True, "session": sid})
            finally:
                post("stopped", {"session": sid})
                if logger is not None:
                    logger.close()

        self._thread = threading.Thread(target=work, daemon=True, name=f"pipeline-{sid}")
        self._thread.start()
        return sid

    def log_applied(self, kind: str, data: dict, view: CaptionView | None = None) -> None:
        """Log what the UI really applied: caption_applied for a visible caption change, else ui_applied."""
        logger = self.logger
        if logger is None or data.get("session", logger.session_id) != logger.session_id:
            return
        ids = {"session": logger.session_id, "id": data.get("id"), "segment_id": data.get("segment_id", data.get("id")),
               "revision": data.get("revision"), "job_id": data.get("job_id"), "applied_kind": kind, "applied_at": time.monotonic()}
        if view is None:
            logger.log_event("ui_applied", ids)
            return
        key = (view.pair_id, view.pair_vi, view.vi_status, view.pending_en)
        if key == self._last_caption:
            return
        self._last_caption = key
        logger.log_event("caption_applied", {**ids, "caption_kind": view.vi_status or None, "tier": view.tier,
                                             "pair_id": view.pair_id, "text_hash": text_hash(view.pair_vi),
                                             "en_hash": text_hash(view.pair_en), "text": view.pair_vi, "en": view.pair_en})

    def close_logger(self, reason: str = "stop") -> None:
        if self.logger is not None:
            self.logger.close(reason=reason)

    def stop(self) -> None:
        self._stop.set()

    def close_memory_when_stopped(self) -> None:
        # A startup in progress may itself be waiting on the manager executor.
        def close() -> None:
            if self._thread is not None:
                self._thread.join()
            self.memory.tasks.submit(self.memory.release)
            self.memory.tasks.shutdown()

        threading.Thread(target=close, name="memory-shutdown").start()

    def join(self, timeout: float = 2.0) -> None:
        if self._thread is not None:
            self._thread.join(timeout)
