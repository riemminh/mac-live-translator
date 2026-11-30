import threading
import time
from collections import deque

from mac_live_translator.translation import reconcile_job, worker
from mac_live_translator.translation.policy import is_filler
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent, wait_for


class CountingCondition(threading.Condition):
    """Counts how often the scheduler lock is taken (a spinning loop takes it constantly)."""

    def __init__(self, lock) -> None:
        super().__init__(lock)
        self.entries = 0

    def __enter__(self):
        self.entries += 1
        return super().__enter__()


def test_worker_does_not_spin_while_reconcile_is_blocked_by_speech(monkeypatch):
    sched = make_scheduler()
    sched.cv = CountingCondition(sched.lock)
    seg, _ = make_segment(sched, ["a"], final="a b")
    sched.high_jobs.clear()
    sched.low_jobs.append((seg, "hello there", time.monotonic()))
    sched.active_speaking = True
    monkeypatch.setattr(reconcile_job, "translate_stream", lambda *a, **k: "xin chào")
    ev, stop = Events(), threading.Event()
    thread = threading.Thread(target=worker.run_translation_worker,
                              args=(CFG, sched, ev, stop, {"translation": 0}, recent()), daemon=True)
    thread.start()
    time.sleep(0.4)
    assert sched.cv.entries <= 6  # old code: tens of thousands of lock acquisitions in 0.4 s
    sched.set_speaking(False)  # ASR finished speaking: the blocked reconcile job must now run
    assert wait_for(lambda: seg.reconciled)
    stop.set()
    with sched.cv:
        sched.cv.notify_all()
    thread.join(2)
    assert not thread.is_alive()


def test_context_snapshot_is_taken_under_the_lock():
    sched = make_scheduler()
    seen: list[bool] = []

    class SpyDeque(deque):
        def __iter__(self):
            seen.append(sched.lock.locked())
            return super().__iter__()

    spy = SpyDeque(["one two", "three"], maxlen=2)
    assert sched.context(spy, ["x"]) == "one two three x"
    assert seen and all(seen)


def test_duplicate_fragment_is_queued_once():
    sched = make_scheduler()
    seg = make_segment(sched, ["z"])[0]
    seg.fragments.clear()
    sched.high_jobs.clear()
    ev, dropped = Events(), {"translation": 0}
    for _ in range(3):
        sched.enqueue(seg, ["we", "ship", "today"], "", dropped, ev, start=0)
    assert len(sched.high_jobs) == 1 and len(seg.fragments) == 1


def test_short_answers_are_not_filler():
    for word in ("Yes.", "No.", "Okay.", "Right.", "So", "Yeah", "Well,"):
        assert not is_filler([word]), word
    assert is_filler(["um"]) and is_filler(["Uh,"])


def test_take_next_holds_reconcile_while_speaking():
    sched = make_scheduler()
    seg, _ = make_segment(sched, ["a"], final="a b")
    sched.high_jobs.clear()
    sched.low_jobs.append((seg, "hello there", time.monotonic()))
    sched.active_speaking = True
    with sched.cv:
        assert sched.take_next(False) is None
    sched.active_speaking = False
    with sched.cv:
        assert sched.take_next(False) == ("reconcile", (seg, "hello there"))
