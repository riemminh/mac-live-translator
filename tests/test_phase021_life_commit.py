"""2c/2e: commit and emit are atomic with invalidation; stale results never land."""

import threading

from mac_live_translator.pipeline.session import SessionEmitter
from mac_live_translator.translation import worker_jobs
from tests.test_lifecycle_jobs import run_job, stub_stream
from tests.test_lifecycle_support import CFG, recent
from tests.test_lifecycle_support import Events, make_scheduler, make_segment


class Mem:
    """Memory stub that records commits and whether the scheduler lock was held."""

    def __init__(self, sched=None) -> None:
        self.sched, self.generation, self.stored, self.lock_held = sched, 1, [], []

    def lookup(self, *a, **k):
        return None

    def commit(self, text, vi, context, kind, gen):
        if kind != "fragment":
            return
        if self.sched is not None:
            held = not self.sched.lock.acquire(blocking=False)
            if not held:
                self.sched.lock.release()
            self.lock_held.append(held)
        if gen == self.generation:
            self.stored.append(text)


def setup(monkeypatch, vi="Xin chào"):
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship", "today"], final="we ship today")
    stub_stream(monkeypatch, lambda *a, **k: vi)
    return sched, seg, frag


def test_memory_commit_runs_under_the_scheduler_lock(monkeypatch):
    sched, seg, frag = setup(monkeypatch)
    mem = Mem(sched)
    worker_jobs.execute_fragment_job(CFG, sched, seg, frag, Events(), threading.Event(), {"translation": 0}, recent(), None, mem)
    assert mem.stored == ["we ship today"] and mem.lock_held == [True]  # old code: commit ran unlocked


def test_invalidation_between_check_and_commit_cannot_commit(monkeypatch):
    """invalidate_from must wait for an in-progress commit, so it lands strictly before or after."""
    sched, seg, frag = setup(monkeypatch)
    in_commit, release, done = threading.Event(), threading.Event(), threading.Event()
    order: list[str] = []

    class Slow(Mem):
        def commit(self, text, vi, context, kind, gen):
            if kind != "fragment":
                return
            in_commit.set()
            release.wait(5)
            order.append("commit")

    def invalidate():
        sched.invalidate_from(seg, ["we", "ship", "tomorrow"], Events())
        order.append("invalidate")
        done.set()

    job = threading.Thread(target=worker_jobs.execute_fragment_job, daemon=True, args=(
        CFG, sched, seg, frag, Events(), threading.Event(), {"translation": 0}, recent(), None, Slow()))
    job.start()
    assert in_commit.wait(5)
    threading.Thread(target=invalidate, daemon=True).start()
    # invalidate_from needs the lock the commit holds: it cannot finish before release
    assert not done.wait(0.2)  # old code: invalidate finished while commit pending
    release.set()
    job.join(5)
    assert done.wait(5) and order == ["commit", "invalidate"]


def test_stop_mid_stream_commits_and_emits_nothing(monkeypatch):
    sched, seg, frag = setup(monkeypatch)
    stop, ev, mem = threading.Event(), Events(), Mem(sched)

    def stream(*a, **k):
        stop.set()
        return "Xin chào"

    stub_stream(monkeypatch, stream)
    worker_jobs.execute_fragment_job(CFG, sched, seg, frag, ev, stop, {"translation": 0}, recent(), None, mem)
    assert mem.stored == [] and ev.of("vietnamese_partial") == [] and "vietnamese_final" not in ev.kinds()


def test_old_memory_generation_is_not_stored(monkeypatch):
    sched, seg, frag = setup(monkeypatch)
    mem = Mem(sched)

    def stream(*a, **k):
        mem.generation += 1  # user cleared persistent memory during the request
        return "Xin chào"

    stub_stream(monkeypatch, stream)
    worker_jobs.execute_fragment_job(CFG, sched, seg, frag, Events(), threading.Event(), {"translation": 0}, recent(), None, mem)
    assert mem.stored == []


def test_closed_old_session_emits_nothing(monkeypatch):
    sched, seg, frag = setup(monkeypatch)
    sink = Events()
    emitter = SessionEmitter(sink, 1)
    emitter.close()  # session 1 ended; the job outlives it
    run_job(sched, seg, frag, emitter)
    assert sink.items == []
