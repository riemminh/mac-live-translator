"""Non-blocking per-session JSONL logger for live testing and performance review."""

from __future__ import annotations

import atexit
import json
import queue
import resource
import threading
import time
from pathlib import Path
from typing import Any

from mac_live_translator.pipeline.session_stats import SessionStats

DEFAULT_LOG_DIR = Path.home() / "Library" / "Application Support" / "mac-live-translator" / "logs"
TRANSCRIPT_KEYS = frozenset({"text", "stable", "preview", "en", "vi", "english", "vietnamese"})
DEFAULT_QUEUE_SIZE = 2048


def _proc_metrics() -> tuple[float | None, float | None]:
    """Return (peak_rss_mib, cpu_time_s) when measurable, else None."""
    try:
        ru = resource.getrusage(resource.RUSAGE_SELF)
        return ru.ru_maxrss / (2**20), ru.ru_utime + ru.ru_stime
    except Exception:
        return None, None


def sanitize_event_data(data: dict[str, Any], include_transcripts: bool) -> dict[str, Any]:
    """Strip transcript fields when transcript logging is disabled."""
    if include_transcripts:
        return dict(data)
    return {k: v for k, v in data.items() if k not in TRANSCRIPT_KEYS}


class SessionLogger:
    """Writes one JSONL file per Start/Stop session on a bounded background queue."""

    def __init__(self, session_id: int, log_dir: Path = DEFAULT_LOG_DIR,
                 include_transcripts: bool = False, max_queue: int = DEFAULT_QUEUE_SIZE) -> None:
        self.session_id, self.log_dir, self.include_transcripts = session_id, Path(log_dir), include_transcripts
        self.path = self.log_dir / f"session_{time.strftime('%Y%m%d_%H%M%S')}_s{session_id}.jsonl"
        self._q: queue.Queue[Any] = queue.Queue(maxsize=max(1, max_queue))
        self._lock, self._closed = threading.Lock(), False
        self._end = threading.Event()
        self._reason = "stop"
        self._events_logged = self._dropped_events = 0
        self._errors: list[str] = []
        self._started_mono = time.monotonic()
        _, self._cpu_start = _proc_metrics()
        self._stats = SessionStats()
        self._thread = threading.Thread(target=self._run, daemon=True, name=f"session-log-{session_id}")
        self._thread.start()
        atexit.register(self.close, 2.0, "quit")  # interpreter exit without Stop still ends the file
        self.log_event("session_start", {"session": session_id, "include_transcripts": include_transcripts, "ts": self._started_mono})

    def log_event(self, kind: str, data: dict[str, Any]) -> None:
        """Enqueue a runtime event without blocking callers."""
        if kind == "health" and "cpu_time_s" not in data:
            rss, cpu = _proc_metrics()
            data = {**data, "cpu_time_s": cpu, "peak_rss_mib": data.get("peak_rss_mib", rss)}
        record = {
            "ts": data.get("ts", time.monotonic()),
            "wall_ts": time.time(),
            "event": kind,
            "session": data.get("session", self.session_id),
            "id": data.get("id"),
            "segment_id": data.get("segment_id", data.get("id")),
            "revision": data.get("revision"),
            "job_id": data.get("job_id"),
            "data": sanitize_event_data(data, self.include_transcripts),
        }
        with self._lock:
            if self._closed:
                return
            self._stats.observe(kind, data)
            if kind == "error" and data.get("fatal"):
                self._reason = "error"
        self._enqueue(record)

    def _enqueue(self, item: Any) -> None:
        try:
            self._q.put_nowait(item)
        except queue.Full:
            with self._lock:
                self._dropped_events += 1

    def close(self, timeout: float = 2.0, reason: str | None = None) -> None:
        """Write session_end, flush everything queued, close the file. Idempotent."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            if reason and self._reason != "error":
                self._reason = reason
        self._end.set()
        self._thread.join(timeout=timeout)
        atexit.unregister(self.close)

    def _build_end(self) -> dict[str, Any]:
        ended = time.monotonic()
        rss, cpu_now = _proc_metrics()
        cpu_delta = (cpu_now - self._cpu_start) if (cpu_now is not None and self._cpu_start is not None) else None
        payload = self._stats.summary(
            session=self.session_id, reason=self._reason, duration_s=ended - self._started_mono,
            include_transcripts=self.include_transcripts, events_logged=self._events_logged + 1,
            dropped_log_events=self._dropped_events, logging_errors=len(self._errors),
            peak_rss_mib=self._stats.peak_rss_mib if self._stats.peak_rss_mib is not None else rss,
            cpu_time_s=cpu_delta,
        )
        return {"ts": ended, "wall_ts": time.time(), "event": "session_end", "session": self.session_id,
                "id": None, "segment_id": None, "revision": None, "job_id": None, "data": payload}

    def _write(self, fh: Any, item: dict[str, Any]) -> None:
        try:
            fh.write(json.dumps(item, ensure_ascii=False, default=str) + "\n")
            with self._lock:
                self._events_logged += 1
        except Exception as exc:
            self._record_error(exc)

    def _run(self) -> None:
        fh = None
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            fh = self.path.open("a", encoding="utf-8", buffering=1)
            while not self._end.is_set() or not self._q.empty():
                try:
                    self._write(fh, self._q.get(timeout=0.05))
                except queue.Empty:
                    pass
            self._write(fh, self._build_end())  # last line, after every queued record
        except Exception as exc:
            self._record_error(exc)
        finally:
            if fh is not None:
                try:
                    fh.flush()
                    fh.close()
                except Exception as exc:
                    self._record_error(exc)

    def _record_error(self, exc: Exception) -> None:
        with self._lock:
            if len(self._errors) < 50:
                self._errors.append(f"{type(exc).__name__}: {exc}"[:200])
