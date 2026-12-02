"""Phase 06.2 C: segment boundaries. Short answers survive, long speech ends at a pause, the 7 s cut is labelled."""

import queue
import threading
import time
from collections import deque

import numpy as np

from mac_live_translator.asr import segmentation
from mac_live_translator.asr.segmentation import silence_needed
from mac_live_translator.config import Config
from mac_live_translator.translation.scheduler import TranslationScheduler

VOICE = np.full((320, 2), 0.3, np.float32)  # 20 ms at 16 kHz
QUIET = np.zeros((320, 2), np.float32)


def run(monkeypatch, text: str, plan: list[tuple[np.ndarray, float]]) -> list[tuple[str, dict]]:
    """Feed (block, seconds) runs to the real ASR worker with a stubbed Whisper; return its events."""
    monkeypatch.setattr(segmentation, "transcribe", lambda pcm, model: text)
    cfg = Config(input_device=-1, input_name="t", output_device=-1, output_name="t", sample_rate=16000)
    lock = threading.Lock()
    scheduler = TranslationScheduler(lock, threading.Condition(lock))
    events: list[tuple[str, dict]] = []
    stop, q = threading.Event(), queue.Queue()
    seq = 0
    for block, seconds in plan:
        for _ in range(round(seconds / 0.02)):
            seq += 1
            q.put((seq, (seq - 1) * 0.02, block))
    t = threading.Thread(target=segmentation.run_asr_worker, daemon=True,
                         args=(cfg, q, scheduler, lambda k, d: events.append((k, d)), stop, {"audio": 0}, deque(maxlen=2)))
    t.start()
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline and not q.empty():
        time.sleep(0.02)
    time.sleep(0.3)
    stop.set()
    t.join(2)
    return events


def ends(events: list[tuple[str, dict]]) -> list[str]:
    return [d["boundary"] for k, d in events if k == "trace" and d.get("stage") == "speech_end"]


def test_silence_needed_shrinks_only_for_long_segments():
    assert silence_needed(2.0, True) == 0.55 and silence_needed(2.0, False) == 0.85
    assert silence_needed(4.5, False) == 0.3 and silence_needed(4.5, True) == 0.3


def test_short_answer_is_kept_as_its_own_natural_segment(monkeypatch):
    events = run(monkeypatch, "Yes.", [(VOICE, 0.7), (QUIET, 0.7)])
    assert [d["text"] for k, d in events if k == "english_final"] == ["Yes."]
    assert ends(events) == ["natural"]
    assert [d["boundary"] for k, d in events if k == "english_final"] == ["natural"]


def test_long_speech_ends_at_a_short_pause_not_at_7_s(monkeypatch):
    events = run(monkeypatch, "one two three four five", [(VOICE, 4.6), (QUIET, 0.4), (VOICE, 1.0), (QUIET, 1.0)])
    assert ends(events) == ["natural", "natural"]  # old code: nothing ends at 0.4 s of silence, one segment


def test_continuous_speech_is_still_cut_at_7_s_and_labelled_forced_max_len(monkeypatch):
    events = run(monkeypatch, "one two three four five", [(VOICE, 8.0), (QUIET, 1.0)])
    assert ends(events)[0] == "forced_max_len"
    assert [d["boundary"] for k, d in events if k == "english_final"][0] == "forced_max_len"
    assert len([k for k, _ in events if k == "english_final"]) >= 2  # no audio is left undecoded
