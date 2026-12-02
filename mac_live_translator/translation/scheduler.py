"""Priority scheduling, job queues, revision invalidation, and speculative coordination."""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Callable

from mac_live_translator.asr.stability import common, tokens
from mac_live_translator.pipeline.metrics import trace
from mac_live_translator.translation.models import Fragment, Segment, SpeculativeJob
from mac_live_translator.translation.priority import BACKLOG_WARN, pick_high_index, reconcile_due


class TranslationScheduler:
    """Coordinates high-priority live fragments, speculative preview, and reconciliation jobs."""

    def __init__(self, lock: threading.Lock, cv: threading.Condition) -> None:

        self.lock = lock
        self.cv = cv
        self.high_jobs: list[tuple[Segment, Fragment]] = []
        self.low_jobs: list[tuple[Segment, str, float]] = []
        self.speculative_job: SpeculativeJob | None = None
        self.active_speculative_cancel: threading.Event | None = None
        self.active_speaking: bool = False
        self.failures: int = 0
        self.reconcile_age: float = 0.0  # seconds the last dequeued reconcile job waited

    def set_speaking(self, speaking: bool) -> None:
        """Update the speaking flag and wake the worker so queued reconcile jobs can run.

        A segment starting or ending makes every pending or running draft stale.
        """
        with self.cv:
            self.active_speaking = speaking
            self.cancel_speculative()
            self.cv.notify_all()

    def take_next(self, fast_preview: bool) -> tuple[str, object] | None:
        """Pop the next runnable job (caller holds the lock), or None so the worker waits.

        Returns ("fragment", (seg, frag)), ("reconcile", (seg, text)) or ("speculative", job).
        Order: live fragment (finished sentences first) > due reconcile > draft. A job that is no
        longer valid is dropped and the search continues.
        """
        while self.high_jobs:
            seg, frag = self.high_jobs.pop(pick_high_index(self.high_jobs))
            if frag in seg.fragments and not seg.finished and not frag.cancel.is_set():
                return "fragment", (seg, frag)
        now = time.monotonic()
        while self.low_jobs and reconcile_due(self.active_speaking, now - self.low_jobs[0][2]):
            seg, text, queued_at = self.low_jobs.pop(0)
            if not seg.finished and not seg.reconciled and not seg.cancelled:
                self.reconcile_age = now - queued_at
                return "reconcile", (seg, text)
        if fast_preview and self.speculative_job is not None:
            job, self.speculative_job = self.speculative_job, None
            if not job.cancel_event.is_set():
                self.active_speculative_cancel = job.cancel_event
                return "speculative", job
        return None

    def cancel_fragments(self, fragments: list[Fragment]) -> None:
        """Signal in-flight requests of discarded fragments to abort (caller holds the lock)."""
        for frag in fragments:
            frag.cancel.set()

    def cancel_speculative(self) -> None:
        """Immediately abort any active speculative inference and drop pending candidates."""
        if self.active_speculative_cancel is not None:
            self.active_speculative_cancel.set()
        self.speculative_job = None

    def set_speculative(self, seg: Segment, english: list[str], context: str) -> None:
        """Schedule a provisional speculative preview job if live queue is not overloaded."""
        with self.cv:
            if len(self.high_jobs) > 0 or len(self.low_jobs) >= 8 or seg.finished:
                self.cancel_speculative()
                return
            if self.active_speculative_cancel is not None:
                self.active_speculative_cancel.set()
            if self.speculative_job is not None and self.speculative_job.english == english \
                    and self.speculative_job.segment_id == seg.id:
                return  # identical draft already pending
            self.speculative_job = SpeculativeJob(
                segment_id=seg.id,
                revision=seg.revision,
                english=english,
                context=context,
                created_at=time.monotonic(),
                seg=seg,
            )
            self.cv.notify()

    def purge_obsolete_jobs(self) -> None:
        """Prune jobs whose fragments or segments were cancelled or finished."""
        self.high_jobs = [(s, f) for s, f in self.high_jobs if f in s.fragments and not s.finished]
        self.low_jobs = [(s, t, q) for s, t, q in self.low_jobs if not s.finished and not s.cancelled]
        if self.speculative_job and self.speculative_job.segment_id:
            for s, _ in self.high_jobs:
                if s.id == self.speculative_job.segment_id and s.finished:
                    self.speculative_job = None
                    break

    @staticmethod
    def committed_words(seg: Segment) -> list[str]:
        """Return all English words currently committed across completed or queued fragments."""
        return [word for frag in seg.fragments for word in frag.english]

    def context(self, recent_final_en: deque[str], prefix_words: list[str]) -> str:
        """build_context under the lock: the translation thread appends to recent_final_en under it."""
        with self.cv:
            return self.build_context(recent_final_en, prefix_words)

    @staticmethod
    def build_context(recent_final_en: deque[str], prefix_words: list[str]) -> str:
        """Compose rolling context from recent finalized sentences and earlier fragment words.

        The caller must hold the scheduler lock (the deque is mutated by another thread).
        """
        parts: list[str] = []
        for past_sent in tuple(recent_final_en):
            parts.extend(tokens(past_sent))
        parts.extend(prefix_words)
        return " ".join(parts[-28:])

    def enqueue(
        self,
        seg: Segment,
        english: list[str],
        context: str,
        dropped: dict[str, int],
        emit: Callable[[str, dict], None],
        start: int | None = None,
    ) -> None:
        """Queue a new high-priority translation fragment for processing.

        start is the caller's index of the first word in the segment. A fragment whose start and
        words match a live fragment is a duplicate. Repeated words at a new position are kept.
        Without start the span is taken to begin after the committed words (never a duplicate).
        """
        if not english:
            return
        with self.cv:
            self.cancel_speculative()
            self.purge_obsolete_jobs()
            if len(self.high_jobs) + len(self.low_jobs) >= 16:
                dropped["translation"] += 1
                emit("translation_skipped", {"id": seg.id, "reason": "queue full; stopping to avoid lost words"})
                raise RuntimeError("Translation queue full; session stopped to avoid losing words")
            committed = len(self.committed_words(seg))
            if start is not None and any(f.start == start and f.english == english for f in seg.fragments):
                return  # same span (start + words) already queued or done for this segment
            if start is not None and start != committed:
                return  # stale span: the segment moved on since the caller looked
            frag = Fragment(seg.revision + 1, english, context, time.monotonic(), start=committed)
            seg.fragments.append(frag)
            seg.revision += 1
            revision = seg.revision
            self.high_jobs.append((seg, frag))
            self.cv.notify()
            queue_len = len(self.high_jobs)
        if queue_len + len(self.low_jobs) == BACKLOG_WARN:  # once per climb; the hard stop is 16
            emit("translation_delayed", {"id": seg.id, "reason": f"translation backlog {BACKLOG_WARN} jobs"})
        trace(emit, seg, "queued", fragment_id=frag.id, revision=revision, queue_size=queue_len)
        emit("coverage", {"id": seg.id, "fragment_id": frag.id, "words": len(english), "queue_size": queue_len})

    def invalidate_from(
        self,
        seg: Segment,
        hypothesis: list[str],
        emit: Callable[[str, dict], None],
    ) -> None:
        """Truncate invalidated fragments when newer ASR hypothesis corrects earlier words."""
        with self.cv:
            self.cancel_speculative()
            matched = common(self.committed_words(seg), hypothesis)
            if matched == len(self.committed_words(seg)):
                return
            keep = 0
            covered = 0
            for frag in seg.fragments:
                covered += len(frag.english)
                if covered > matched:
                    break
                keep += 1
            self.cancel_fragments(seg.fragments[keep:])
            seg.fragments = seg.fragments[:keep]
            seg.revision += 1
            seg.corrections += 1
            revision = seg.revision
            self.purge_obsolete_jobs()
            surviving_vi = " ".join(f.vietnamese for f in seg.fragments if f.vietnamese).strip()
        seg.shown_vi = surviving_vi
        emit("translation_revision", {"id": seg.id, "revision": revision, "preview": surviving_vi})
