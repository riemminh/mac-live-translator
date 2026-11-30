import threading

import pytest

from mac_live_translator.translation import worker, worker_jobs
from mac_live_translator.translation.failure import FatalTranslationError
from mac_live_translator.translation.ollama import TranslationCancelled
from mac_live_translator.translation.reconcile import maybe_finalize
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent, wait_for


def run_job(sched, seg, frag, ev, stop=None, dropped=None):
    worker_jobs.execute_fragment_job(CFG, sched, seg, frag, ev, stop or threading.Event(),
                                     dropped if dropped is not None else {"translation": 0}, recent())


def stub_stream(monkeypatch, fn):
    monkeypatch.setattr(worker_jobs, "translate_stream", fn)


def test_stale_revision_result_is_not_committed_or_shown(monkeypatch):
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship", "today"], final="we ship today")
    ev = Events()

    def stream(text, model, on_token, cancel, **kw):
        sched.invalidate_from(seg, ["we", "ship", "tomorrow"], ev)  # ASR corrected the words mid-request
        return "Chúng tôi giao hàng hôm nay"

    stub_stream(monkeypatch, stream)
    run_job(sched, seg, frag, ev)
    assert frag.vietnamese == "" and seg.fragments == []
    assert "vietnamese_final" not in ev.kinds()
    assert all(d["text"] == "" for d in ev.of("vietnamese_partial"))


def test_invalidation_cancels_the_in_flight_request(monkeypatch):
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship", "today"], final="we ship today")
    ev, started, outcome = Events(), threading.Event(), []

    def stream(text, model, on_token, cancel, **kw):
        started.set()
        while not cancel.is_set():  # a real request keeps streaming until cancelled
            threading.Event().wait(0.005)
        raise TranslationCancelled("cancelled")

    stub_stream(monkeypatch, stream)
    t = threading.Thread(target=lambda: outcome.append(run_job(sched, seg, frag, ev)), daemon=True)
    t.start()
    assert started.wait(2)
    sched.invalidate_from(seg, ["something", "else"], ev)
    t.join(2)
    assert not t.is_alive(), "stale request kept running after invalidation"


def test_stop_cancels_a_request_that_is_already_running(monkeypatch):
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship"], final="we ship")
    ev, started, stop = Events(), threading.Event(), threading.Event()

    def stream(text, model, on_token, cancel, **kw):
        started.set()
        while not cancel.is_set():
            threading.Event().wait(0.005)
        raise TranslationCancelled("cancelled")

    stub_stream(monkeypatch, stream)
    t = threading.Thread(target=run_job, args=(sched, seg, frag, ev, stop), daemon=True)
    t.start()
    assert started.wait(2)
    stop.set()  # old code passed a token chosen once at call time, so this was ignored
    t.join(2)
    assert not t.is_alive()


def test_fragment_failure_skips_visibly_and_keeps_session(monkeypatch):
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship"], final="we ship")
    ev = Events()

    def boom(*a, **k):
        raise RuntimeError("read timeout")

    stub_stream(monkeypatch, boom)
    run_job(sched, seg, frag, ev)  # old code: exception escaped and killed the session
    skipped = ev.of("translation_skipped")
    assert len(skipped) == 1 and "read timeout" in skipped[0]["reason"] and skipped[0]["fragment_id"] == frag.id
    assert seg.finished and "vietnamese_final" not in ev.kinds()


def test_repeated_failures_become_fatal(monkeypatch):
    sched = make_scheduler()
    ev = Events()
    stub_stream(monkeypatch, lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    with pytest.raises(FatalTranslationError):
        for _ in range(3):
            seg, frag = make_segment(sched, ["a", "b"], final="a b")
            run_job(sched, seg, frag, ev)


def test_worker_loop_survives_unexpected_exception(monkeypatch):
    sched = make_scheduler()
    seg1, frag1 = make_segment(sched, ["a"], final="a")
    seg2, frag2 = make_segment(sched, ["b"], final="b")
    ev, stop, calls = Events(), threading.Event(), []

    def flaky(cfg, scheduler, seg, frag, *a, **k):
        calls.append(frag)
        if len(calls) == 1:
            raise ValueError("bug")

    monkeypatch.setattr(worker, "execute_fragment_job", flaky)
    t = threading.Thread(target=worker.run_translation_worker,
                         args=(CFG, sched, ev, stop, {"translation": 0}, recent()), daemon=True)
    t.start()
    assert wait_for(lambda: len(calls) == 2)
    errors = ev.of("error")
    stop.set()
    with sched.cv:
        sched.cv.notify_all()
    t.join(2)
    assert errors and errors[0]["fatal"] is False and "bug" in errors[0]["text"]


def test_final_is_emitted_exactly_once_under_concurrency():
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship"], final="we ship")
    frag.status, frag.vietnamese = "done", "Chúng tôi giao"
    ev, history = Events(), recent()
    threads = [threading.Thread(target=maybe_finalize, args=(seg, sched, history, ev)) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(ev.of("vietnamese_final")) == 1 and list(history) == ["we ship"]


@pytest.mark.parametrize("word,vi", [("Yes.", "Vâng."), ("No.", "Không."), ("Okay.", "Được."), ("Right.", "Đúng."), ("So", "Vậy")])
def test_short_answers_are_translated_and_shown_as_final(monkeypatch, word, vi):
    sched = make_scheduler()
    seg, frag = make_segment(sched, [word], final=word)
    ev = Events()
    stub_stream(monkeypatch, lambda text, model, on_token, cancel, **kw: vi)
    from mac_live_translator.translation.policy import is_filler
    seg.is_filler = is_filler([word])
    run_job(sched, seg, frag, ev)
    final = ev.of("vietnamese_final")
    assert len(final) == 1 and final[0]["text"] == vi and final[0]["is_filler"] is False


def test_failure_of_a_cancelled_fragment_does_not_skip_the_segment(monkeypatch):
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship"], final="we ship")
    ev = Events()

    def stream(text, model, on_token, cancel, **kw):
        sched.invalidate_from(seg, ["we", "sail"], ev)  # fragment cancelled, then the closed stream raises
        raise ConnectionError("stream closed")

    stub_stream(monkeypatch, stream)
    dropped = {"translation": 0}
    run_job(sched, seg, frag, ev, dropped=dropped)
    assert not seg.finished and not seg.cancelled and sched.failures == 0
    assert "translation_skipped" not in ev.kinds() and dropped["translation"] == 1


def test_cancelled_fragment_does_not_emit_a_partial(monkeypatch):
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship"], final="we ship")
    ev = Events()

    def stream(text, model, on_token, cancel, **kw):
        frag.cancel.set()  # cancelled while still listed in seg.fragments
        on_token("Chúng")
        raise TranslationCancelled("cancelled")

    stub_stream(monkeypatch, stream)
    run_job(sched, seg, frag, ev)
    assert ev.of("vietnamese_partial") == []
