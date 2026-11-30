"""Memory wired into the translation jobs: hit/miss, final commit, lifecycle fences. All stubs."""

import threading

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.persistent import PersistentMemory
from mac_live_translator.translation import worker_jobs
from mac_live_translator.translation.models import SpeculativeJob
from mac_live_translator.translation.reconcile import maybe_finalize
from mac_live_translator.translation.speculative_worker import execute_speculative_job
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent, wait_for

EN, VI = "we ship the release today", "Hôm nay chúng tôi giao hàng"


class Llm:
    """Stub for translate_stream that counts calls."""

    def __init__(self, result=VI, hook=None):
        self.calls, self.result, self.hook = 0, result, hook

    def __call__(self, text, model, on_token, cancel, **kw):
        self.calls += 1
        if self.hook:
            self.hook()
        return self.result


def run(monkeypatch, llm, memory, words=("we", "ship", "the", "release", "today"), final=EN):
    monkeypatch.setattr(worker_jobs, "translate_stream", llm)
    sched = make_scheduler()
    seg, frag = make_segment(sched, list(words), final=final)
    ev = Events()
    worker_jobs.execute_fragment_job(CFG, sched, seg, frag, ev, threading.Event(), {"translation": 0}, recent(), memory=memory)
    return sched, seg, frag, ev


def test_miss_calls_llm_then_hit_skips_it(monkeypatch):
    mem = TranslationMemory("m")
    llm = Llm()
    _, seg, frag, ev = run(monkeypatch, llm, mem)
    assert llm.calls == 1 and frag.tier == "llm"
    assert ev.of("vietnamese_final")[0]["tier"] == "llm"
    llm2 = Llm(result="KHÔNG ĐƯỢC GỌI")
    _, seg2, frag2, ev2 = run(monkeypatch, llm2, mem)
    assert llm2.calls == 0 and frag2.vietnamese == VI
    assert ev2.of("vietnamese_partial")[-1]["tier"] == "session_exact"  # normal event contract
    assert ev2.of("vietnamese_final")[0]["tier"] == "session_exact"
    assert ev2.of("vietnamese_final")[0]["text"] == VI


def test_memory_off_is_the_llm_only_baseline(monkeypatch):
    llm = Llm()
    run(monkeypatch, llm, None)
    run(monkeypatch, llm, None)
    assert llm.calls == 2


def test_duplicate_final_commits_once(monkeypatch):
    mem = TranslationMemory("m")
    calls = []
    real = mem.commit
    mem.commit = lambda *a: calls.append(a) or real(*a)
    sched, seg, frag, ev = run(monkeypatch, Llm(), mem)
    maybe_finalize(seg, sched, recent(), ev, memory=mem)
    maybe_finalize(seg, sched, recent(), ev, memory=mem)
    assert len(ev.of("vietnamese_final")) == 1
    assert [c[3] for c in calls] == ["fragment", "full"]


def test_stop_start_race_does_not_commit_into_new_session(monkeypatch):
    mem = TranslationMemory("m")
    llm = Llm(hook=mem.reset_session)  # Stop/Start happens while the request is in flight
    run(monkeypatch, llm, mem)
    assert len(mem.session) == 0
    assert mem.lookup(EN) is None


def test_stale_revision_is_not_stored(monkeypatch):
    mem = TranslationMemory("m")
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship", "the", "release", "today"], final=EN)
    ev = Events()
    llm = Llm(hook=lambda: sched.invalidate_from(seg, ["we", "ship", "the", "release", "tomorrow"], ev))
    monkeypatch.setattr(worker_jobs, "translate_stream", llm)
    worker_jobs.execute_fragment_job(CFG, sched, seg, frag, ev, threading.Event(), {"translation": 0}, recent(), memory=mem)
    assert len(mem.session) == 0


def test_cancelled_and_failed_requests_store_nothing(monkeypatch):
    mem = TranslationMemory("m")

    def eof(*a, **k):
        raise RuntimeError("Ollama stream ended without a done event; partial translation rejected.")

    run(monkeypatch, eof, mem)
    assert len(mem.session) == 0


def test_low_quality_model_output_is_not_stored(monkeypatch, tmp_path):
    pm = PersistentMemory(str(tmp_path / "m.db"), "m", lambda s: None)
    mem = TranslationMemory("m", persistent=pm)
    run(monkeypatch, Llm(result="we ship the release today"), mem)  # untranslated copy
    mem.close()
    assert len(mem.session) == 0 and len(pm._index) == 0


def test_speculative_draft_is_never_stored(monkeypatch):
    mem = TranslationMemory("m")
    monkeypatch.setattr("mac_live_translator.translation.speculative_worker.translate_stream", Llm())
    job = SpeculativeJob(1, 1, ["we", "ship", "the", "release", "today"], "", 0.0)
    execute_speculative_job(CFG, make_scheduler(), job, Events(), threading.Event())
    assert len(mem.session) == 0 and mem.lookup(EN) is None


def test_only_full_final_is_persisted_and_survives_restart(monkeypatch, tmp_path):
    db = str(tmp_path / "m.db")
    mem = TranslationMemory("m", persistent=PersistentMemory(db, "m", lambda s: None, allow_unverified=True))
    run(monkeypatch, Llm(), mem)  # model output persists only because allow_unverified is opted in here
    mem.close()
    mem2 = TranslationMemory("m", persistent=PersistentMemory(db, "m", lambda s: None, allow_unverified=True))
    assert wait_for(lambda: mem2.lookup(EN) is not None)
    llm = Llm(result="NOT CALLED")
    _, _, frag, ev = run(monkeypatch, llm, mem2)
    mem2.close()
    assert llm.calls == 0 and frag.tier == "persistent_exact" and frag.vietnamese == VI
    assert ev.of("vietnamese_final")[0]["tier"] == "persistent_exact"


def test_exact_hits_are_not_recommitted_or_upgraded(monkeypatch):
    mem = TranslationMemory("m")
    mem.verify(EN, "Bản đã duyệt")
    llm = Llm()
    run(monkeypatch, llm, mem)
    assert llm.calls == 0
    assert mem.lookup(EN).level == "user_verified"


def test_final_with_uncovered_words_is_not_stored_as_full(monkeypatch):
    mem = TranslationMemory("m")
    run(monkeypatch, Llm(), mem, final="we ship the release today please")  # fragment covers 5 of 6 words
    assert mem.lookup("we ship the release today please") is None
    assert mem.lookup(EN, kinds=("full",)) is None
