"""Phase 06 counters: stubs only, no Ollama/Whisper/audio."""

import threading
import time

from mac_live_translator.gui.event_drain import EventBuffer
from mac_live_translator.pipeline.metrics import text_hash
from mac_live_translator.translation import speculative_worker as sw
from mac_live_translator.translation.models import SpeculativeJob
from tests.test_lifecycle_support import CFG, Events, make_scheduler


def job(cancelled=False):
    j = SpeculativeJob(1, 1, ["we", "fix", "the", "login", "bug"], "", time.monotonic() - 0.5)
    if cancelled:
        j.cancel_event.set()
    return j


def stages(ev):
    return [d["stage"] for d in ev.of("trace")]


def test_text_hash_ignores_case_and_spacing():
    assert text_hash("Fix  the BUG") == text_hash("fix the bug") != text_hash("fix the bugs")


def test_speculative_started_and_completed_carry_hash_and_queue_age(monkeypatch):
    monkeypatch.setattr(sw, "translate_stream", lambda *a, **k: "bản dịch")
    ev = Events()
    sw.execute_speculative_job(CFG, make_scheduler(), job(), ev, threading.Event())
    assert stages(ev) == ["spec_started", "spec_completed"]
    first = ev.of("trace")[0]
    assert first["text_hash"] == text_hash("we fix the login bug") and first["queue_age"] >= 0.5


def test_speculative_cancelled_before_start_is_counted(monkeypatch):
    ev = Events()
    sw.execute_speculative_job(CFG, make_scheduler(), job(cancelled=True), ev, threading.Event())
    assert stages(ev) == ["spec_cancelled"] and ev.of("trace")[0]["started"] is False


def test_speculative_cancelled_midstream_is_counted(monkeypatch):
    def fake(text, model, token, cancel, **k):
        raise sw.TranslationCancelled("x")
    monkeypatch.setattr(sw, "translate_stream", fake)
    ev = Events()
    sw.execute_speculative_job(CFG, make_scheduler(), job(), ev, threading.Event())
    assert stages(ev) == ["spec_started", "spec_cancelled"]


def test_event_buffer_reports_events_dropped():
    buf = EventBuffer(max_drafts=1)
    buf.put("english_partial", {"id": 1}), buf.put("english_partial", {"id": 2})
    assert buf.counters()["events_dropped"] == 1
