"""Phase 06 lifecycle: priority, starvation bound, never-drop events, stale backend result."""

import queue
import threading
import time

from mac_live_translator.gui.event_drain import EventBuffer
from mac_live_translator.pipeline.queueing import put_making_room
from mac_live_translator.translation import worker_jobs
from mac_live_translator.translation.models import Fragment, Segment
from mac_live_translator.translation.priority import MAX_RECONCILE_WAIT
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent


def spec(sched, seg, words=("we", "fix", "the", "bug")):
    sched.set_speculative(seg, list(words), "")


# (a) stale drafts
def test_draft_never_runs_before_a_due_reconcile():
    sched = make_scheduler()
    seg, _ = make_segment(sched, ["a"], final="a b")
    sched.high_jobs.clear()
    sched.low_jobs.append((seg, "a b", time.monotonic()))
    spec(sched, Segment(2, 0.0))
    with sched.cv:
        assert sched.take_next(True)[0] == "reconcile"  # old code: the draft went first


def test_segment_start_and_end_cancel_pending_and_running_drafts():
    sched = make_scheduler()
    spec(sched, Segment(1, 0.0))
    running = threading.Event()
    sched.active_speculative_cancel = running
    sched.set_speaking(True)  # next segment began: the old draft is stale
    assert sched.speculative_job is None and running.is_set()


def test_draft_not_scheduled_while_a_fragment_waits():
    sched = make_scheduler()
    seg, _ = make_segment(sched, ["a", "b", "c", "d"])
    spec(sched, Segment(2, 0.0))
    assert sched.speculative_job is None
    with sched.cv:
        assert sched.take_next(True)[0] == "fragment"


# (b) ordering and starvation
def test_finished_sentence_fragment_goes_before_older_live_fragment():
    sched = make_scheduler()
    live, f1 = make_segment(sched, ["a", "b"])
    done = Segment(2, 0.0, final_english="x y")
    f2 = Fragment(1, ["x", "y"], "", 0.0)
    done.fragments.append(f2)
    sched.high_jobs.append((done, f2))
    with sched.cv:
        assert sched.take_next(False) == ("fragment", (done, f2))  # old code: FIFO, f1 first
        assert sched.take_next(False) == ("fragment", (live, f1))


def test_same_segment_fragments_keep_their_order():
    sched = make_scheduler()
    seg, f1 = make_segment(sched, ["a", "b"], final="a b c")
    f2 = Fragment(2, ["c"], "", 0.0)
    seg.fragments.append(f2)
    sched.high_jobs.append((seg, f2))
    with sched.cv:
        assert sched.take_next(False)[1] == (seg, f1)


def test_reconcile_waiting_behind_speech_runs_after_the_bound():
    sched = make_scheduler()
    seg, _ = make_segment(sched, ["a"], final="a b")
    sched.high_jobs.clear()
    sched.active_speaking = True
    sched.low_jobs.append((seg, "a b", time.monotonic() - 1))
    with sched.cv:
        assert sched.take_next(False) is None
    sched.low_jobs[0] = (seg, "a b", time.monotonic() - MAX_RECONCILE_WAIT - 1)
    with sched.cv:
        assert sched.take_next(False)[0] == "reconcile"  # old code: starved while speech continued
        assert sched.reconcile_age >= MAX_RECONCILE_WAIT


def test_aged_reconcile_still_yields_to_a_waiting_fragment():
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["a", "b"])
    sched.active_speaking = True
    sched.low_jobs.append((Segment(9, 0.0), "old", time.monotonic() - 99))
    with sched.cv:
        assert sched.take_next(False)[0] == "fragment"


# (c) never drop revision / cancel / final
def test_event_buffer_keeps_revisions_when_drafts_overflow():
    buf = EventBuffer(max_drafts=2)
    buf.put("translation_revision", {"id": 1, "revision": 2})
    for i in range(10):
        buf.put("english_partial", {"id": 10 + i})
    kinds = [k for k, _ in buf.drain()]
    assert "translation_revision" in kinds and buf.counters()["events_dropped"] == 8  # old code: revision evicted first


def test_put_making_room_evicts_a_draft_never_a_critical_event():
    q: queue.Queue = queue.Queue(maxsize=2)
    q.put(("vietnamese_cancelled", {})), q.put(("vietnamese_partial", {}))
    dropped: dict[str, int] = {}
    assert put_making_room(q, ("vietnamese_final", {}), dropped)
    assert [k for k, _ in q.queue] == ["vietnamese_cancelled", "vietnamese_final"] and dropped == {"events": 1}


def test_put_making_room_refuses_rather_than_evict_critical():
    q: queue.Queue = queue.Queue(maxsize=1)
    q.put(("translation_revision", {}))
    assert put_making_room(q, ("english_partial", {})) is False and q.qsize() == 1  # old code: dropped the revision


# (d) non-cancellable backend, bounded visible backlog
def test_result_of_a_backend_that_ignores_cancel_is_discarded_and_traced(monkeypatch):
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship", "today"], final="we ship today")
    ev = Events()

    def stream(text, model, on_token, cancel, **kw):
        frag.cancel.set()  # cancel arrived, but this backend returns a full result anyway
        return "Chúng tôi giao hàng hôm nay"

    monkeypatch.setattr(worker_jobs, "translate_stream", stream)
    worker_jobs.execute_fragment_job(CFG, sched, seg, frag, ev, threading.Event(), {"translation": 0}, recent())
    assert frag.vietnamese == "" and "vietnamese_final" not in ev.kinds()
    assert [d["stage"] for d in ev.of("trace")].count("stale_discarded") == 1


def test_backlog_is_reported_once_when_it_reaches_the_warning_level():
    sched = make_scheduler()
    ev, dropped = Events(), {"translation": 0}
    for i in range(1, 9):
        seg = Segment(i, 0.0)
        sched.enqueue(seg, ["we", "fix", "the", "bug"], "", dropped, ev)
    delayed = ev.of("translation_delayed")
    assert len(delayed) == 1 and "backlog" in delayed[0]["reason"]  # old code: silent until the hard stop
