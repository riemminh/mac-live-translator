"""Shared builders for lifecycle tests (no Ollama, Whisper or audio needed)."""

from __future__ import annotations

import threading
import time
from collections import deque
from types import SimpleNamespace

from mac_live_translator.translation.models import Fragment, Segment
from mac_live_translator.translation.scheduler import TranslationScheduler

CFG = SimpleNamespace(fast_preview=False, translation_model="stub")


class Events:
    """Thread-safe emit sink."""

    def __init__(self) -> None:
        self.items: list[tuple[str, dict]] = []
        self.lock = threading.Lock()

    def __call__(self, kind: str, data: dict) -> None:
        with self.lock:
            self.items.append((kind, data))

    def kinds(self) -> list[str]:
        with self.lock:
            return [k for k, _ in self.items]

    def of(self, kind: str) -> list[dict]:
        with self.lock:
            return [d for k, d in self.items if k == kind]


def make_scheduler() -> TranslationScheduler:
    lock = threading.Lock()
    return TranslationScheduler(lock, threading.Condition(lock))


def make_segment(scheduler: TranslationScheduler, words: list[str], final: str | None = None) -> tuple[Segment, Fragment]:
    seg = Segment(1, time.monotonic())
    frag = Fragment(1, words, "", time.monotonic())
    seg.fragments.append(frag)
    seg.revision = 1
    seg.final_english = final
    scheduler.high_jobs.append((seg, frag))
    return seg, frag


def recent() -> deque[str]:
    return deque(maxlen=2)


def wait_for(predicate, timeout: float = 3.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()
