"""2b: Stop reaches reconcile and speculative tokens; nothing is emitted or committed after it."""

import threading

from mac_live_translator.translation import reconcile_job
from mac_live_translator.translation.cancel import SegmentCancel, job_cancel
from mac_live_translator.translation.models import SpeculativeJob
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent


class Mem:
    def __init__(self) -> None:
        self.committed: list[str] = []
        self.generation = 0

    def lookup(self, *a, **k):
        return None

    def commit(self, text, vi, ctx, kind, gen):
        self.committed.append(text)


def ready_segment():
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship", "today"], final="we ship today")
    frag.status, frag.vietnamese = "done", "Chúng tôi giao hôm nay"
    return sched, seg


def test_stop_during_reconcile_stream_emits_and_commits_nothing(monkeypatch):
    sched, seg = ready_segment()
    stop, ev, mem, seen = threading.Event(), Events(), Mem(), []

    def stream(text, model, on_token, cancel, **kw):
        seen.append(cancel)
        stop.set()  # user pressed Stop while the request streams
        if cancel.is_set():
            raise reconcile_job.TranslationCancelled("stopped")
        return "late"

    monkeypatch.setattr(reconcile_job, "translate_stream", stream)
    reconcile_job.execute_reconcile_job(CFG, sched, seg, "we ship today", ev, recent(), None, mem, stop)
    assert seen and "vietnamese_final" not in ev.kinds() and mem.committed == []
    assert not seg.finished and not seg.reconciled


def test_stop_after_stream_returns_before_finalize(monkeypatch):
    sched, seg = ready_segment()
    stop, ev, mem = threading.Event(), Events(), Mem()

    def stream(*a, **k):
        stop.set()
        return "late result"  # a stream that ignores the token must still be discarded

    monkeypatch.setattr(reconcile_job, "translate_stream", stream)
    reconcile_job.execute_reconcile_job(CFG, sched, seg, "we ship today", ev, recent(), None, mem, stop)
    assert "vietnamese_final" not in ev.kinds() and mem.committed == [] and not seg.finished


def test_reconcile_already_stopped_does_not_call_ollama(monkeypatch):
    sched, seg = ready_segment()
    stop = threading.Event()
    stop.set()
    monkeypatch.setattr(reconcile_job, "translate_stream", lambda *a, **k: (_ for _ in ()).throw(AssertionError))
    reconcile_job.execute_reconcile_job(CFG, sched, seg, "x", Events(), recent(), None, None, stop)


def test_job_cancel_is_any_of_stop_and_own():
    stop, own = threading.Event(), threading.Event()
    job = SpeculativeJob(1, 1, ["a"], "", 0.0, own)
    token = job_cancel(stop, job.cancel_event)
    assert not token.is_set()
    own.set()
    assert token.is_set()
    own.clear()
    stop.set()
    assert token.is_set()


def test_segment_cancel_follows_finished_and_cancelled():
    _, seg = ready_segment()
    token = SegmentCancel(seg)
    assert not token.is_set()
    seg.cancelled = True
    assert token.is_set()
