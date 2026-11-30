"""Non-blocking per-session JSONL logger for live testing and performance review."""

from __future__ import annotations

import json
import queue
import resource
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any

DEFAULT_LOG_DIR = Path.home() / "Library" / "Application Support" / "mac-live-translator" / "logs"
TRANSCRIPT_KEYS = frozenset({"text", "stable", "preview", "en", "vi", "english", "vietnamese"})
DEFAULT_QUEUE_SIZE = 2048
_STOP = object()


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
        self._events_logged = self._dropped_events = 0
        self._errors: list[str] = []
        self._started_mono = time.monotonic()
        _, self._cpu_start = _proc_metrics()
        self._stats = _SessionStats()
        self._thread = threading.Thread(target=self._run, daemon=True, name=f"session-log-{session_id}")
        self._thread.start()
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
            "revision": data.get("revision"),
            "data": sanitize_event_data(data, self.include_transcripts),
        }
        with self._lock:
            if self._closed:
                return
            self._stats.observe(kind, data)
        self._enqueue(record)

    def log_ui_applied(self, kind: str, data: dict[str, Any], applied_at: float | None = None) -> None:
        """Record actual GUI application timestamp for caption/status events."""
        self.log_event("ui_applied", {
            "session": data.get("session", self.session_id),
            "id": data.get("id"),
            "revision": data.get("revision"),
            "applied_kind": kind,
            "applied_at": time.monotonic() if applied_at is None else applied_at,
        })

    def _enqueue(self, item: Any) -> None:
        try:
            self._q.put_nowait(item)
        except queue.Full:
            with self._lock:
                self._dropped_events += 1

    def close(self, timeout: float = 2.0) -> None:
        """Emit session_summary, flush queued records, and close the JSONL file."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            summary = self._build_summary()
        # Put summary and stop sentinel; if queue is full, drain oldest non-sentinel? No, wait briefly or put.
        for item in (summary, _STOP):
            try:
                self._q.put(item, timeout=0.5)
            except queue.Full:
                with self._lock:
                    self._dropped_events += 1
        self._thread.join(timeout=timeout)

    def _build_summary(self) -> dict[str, Any]:
        ended = time.monotonic()
        rss, cpu_now = _proc_metrics()
        cpu_delta = (cpu_now - self._cpu_start) if (cpu_now is not None and self._cpu_start is not None) else None
        payload = self._stats.summary(
            session=self.session_id, duration_s=ended - self._started_mono,
            include_transcripts=self.include_transcripts, events_logged=self._events_logged,
            dropped_log_events=self._dropped_events, logging_errors=len(self._errors),
            peak_rss_mib=self._stats.peak_rss_mib if self._stats.peak_rss_mib is not None else rss,
            cpu_time_s=cpu_delta,
        )
        return {"ts": ended, "wall_ts": time.time(), "event": "session_summary",
                "session": self.session_id, "id": None, "revision": None, "data": payload}

    def _run(self) -> None:
        fh = None
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            fh = self.path.open("a", encoding="utf-8", buffering=1)
            while True:
                item = self._q.get()
                if item is _STOP:
                    break
                try:
                    fh.write(json.dumps(item, ensure_ascii=False, default=str) + "\n")
                    with self._lock:
                        self._events_logged += 1
                except Exception as exc:
                    self._record_error(exc)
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


class _SessionStats:
    """Lightweight per-session counters for session_summary; missing metrics stay None."""

    def __init__(self) -> None:
        self.segments: set[Any] = set()
        self.english_finals = self.vietnamese_finals = self.incomplete = self.cancelled = 0
        self.stale_discarded = self.asr_decodes = self.commits_stored = self.commits_rejected = 0
        self.engine_calls: Counter[str] = Counter()
        self.lookups: Counter[str] = Counter()
        self.peak_rss_mib: float | None = None

    def observe(self, kind: str, data: dict[str, Any]) -> None:
        sid = data.get("id")
        if kind in ("english_final", "vietnamese_final") and sid is not None:
            self.segments.add(sid)
        if kind == "english_final":
            self.english_finals += 1
        elif kind == "vietnamese_final":
            self.vietnamese_finals += 1
        elif kind in ("translation_incomplete", "translation_skipped"):
            self.incomplete += 1
        elif kind == "vietnamese_cancelled":
            self.cancelled += 1
        elif kind == "asr_latency":
            self.asr_decodes += 1
        elif kind == "engine_inference":
            self.engine_calls[str(data.get("job") or "unknown")] += 1
        elif kind == "memory_lookup":
            self.lookups[str(data.get("tier") or "miss")] += 1
        elif kind == "memory_commit":
            self.commits_stored += int(bool(data.get("stored")))
            self.commits_rejected += int(not data.get("stored"))
        elif kind == "trace" and data.get("stage") == "stale_discarded":
            self.stale_discarded += 1
        elif kind == "health" and isinstance(data.get("peak_rss_mib"), (int, float)):
            rss = float(data["peak_rss_mib"])
            self.peak_rss_mib = rss if self.peak_rss_mib is None else max(self.peak_rss_mib, rss)

    def summary(self, **meta: Any) -> dict[str, Any]:
        return {
            **meta, "segments_seen": len(self.segments), "english_finals": self.english_finals,
            "vietnamese_finals": self.vietnamese_finals, "incomplete_count": self.incomplete,
            "cancelled_count": self.cancelled, "stale_discarded_count": self.stale_discarded,
            "asr_decodes": self.asr_decodes, "engine_calls_total": sum(self.engine_calls.values()),
            "engine_calls_by_job": dict(self.engine_calls), "memory_lookups": dict(self.lookups),
            "memory_commits_stored": self.commits_stored, "memory_commits_rejected": self.commits_rejected,
        }
