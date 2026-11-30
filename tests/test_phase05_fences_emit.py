"""Emitter side: the audio-overflow cancel carries the revision it cancels (PRE-FIX FAIL: key was absent)."""

import queue
import threading
import time
from collections import deque

import numpy as np

from mac_live_translator.asr import segmentation
from mac_live_translator.config import Config
from mac_live_translator.translation.scheduler import TranslationScheduler


def test_overflow_cancel_carries_revision(monkeypatch):
    monkeypatch.setattr(segmentation, "transcribe", lambda pcm, model: "hello there my dear friend")
    cfg = Config(input_device=-1, input_name="t", output_device=-1, output_name="t", sample_rate=16000)
    lock = threading.Lock()
    scheduler = TranslationScheduler(lock, threading.Condition(lock))
    events: list[tuple[str, dict]] = []
    stop, q = threading.Event(), queue.Queue()
    block = np.full((320, 2), 0.3, np.float32)
    for seq in range(1, 61):
        q.put((seq, 0.0, block))
    q.put((70, 0.0, block))  # sequence gap = dropped audio
    t = threading.Thread(target=segmentation.run_asr_worker, daemon=True,
                         args=(cfg, q, scheduler, lambda k, d: events.append((k, d)), stop, {"audio": 0}, deque(maxlen=2)))
    t.start()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and not any(k == "vietnamese_cancelled" for k, _ in events):
        time.sleep(0.02)
    stop.set()
    t.join(2)
    cancels = [d for k, d in events if k == "vietnamese_cancelled"]
    assert cancels and isinstance(cancels[0]["revision"], int)
