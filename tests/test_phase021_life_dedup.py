"""2a: dedup uses fragment span (start + words), never the text alone."""

from tests.test_lifecycle_support import Events, make_scheduler, make_segment


def fresh():
    sched = make_scheduler()
    seg = make_segment(sched, ["z"])[0]
    seg.fragments.clear()
    sched.high_jobs.clear()
    seg.revision = 0
    return sched, seg, Events(), {"translation": 0}


def test_same_span_queued_twice_is_one_job():
    sched, seg, ev, dropped = fresh()
    for _ in range(3):
        sched.enqueue(seg, ["we", "ship", "today", "ok"], "", dropped, ev, start=0)
    assert len(sched.high_jobs) == 1 and len(seg.fragments) == 1


def test_intentional_repeat_at_new_span_is_kept():
    sched, seg, ev, dropped = fresh()
    sched.enqueue(seg, ["no", "no", "no", "no"], "", dropped, ev, start=0)
    sched.enqueue(seg, ["no", "no", "no", "no"], "", dropped, ev, start=4)
    assert [f.start for f in seg.fragments] == [0, 4]
    assert len(sched.high_jobs) == 2


def test_repeat_without_caller_span_is_never_collapsed():
    sched, seg, ev, dropped = fresh()
    for _ in range(2):
        sched.enqueue(seg, ["very", "very", "very", "very"], "", dropped, ev)
    assert len(sched.high_jobs) == 2


def test_stale_span_is_dropped():
    sched, seg, ev, dropped = fresh()
    sched.enqueue(seg, ["a", "b", "c", "d"], "", dropped, ev, start=0)
    sched.enqueue(seg, ["x", "y", "z", "w"], "", dropped, ev, start=2)  # segment already moved past 2
    assert len(sched.high_jobs) == 1


def test_span_can_be_requeued_after_invalidation():
    sched, seg, ev, dropped = fresh()
    sched.enqueue(seg, ["yes", "yes", "yes", "yes"], "", dropped, ev, start=0)
    sched.invalidate_from(seg, ["yes", "no"], ev)  # fragment dropped by ASR correction
    sched.enqueue(seg, ["yes", "yes", "yes", "yes"], "", dropped, ev, start=0)
    assert len(seg.fragments) == 1 and not seg.fragments[0].cancel.is_set()
