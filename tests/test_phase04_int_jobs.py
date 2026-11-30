"""Phase 04 integration: chain inside the fragment, finalize and speculative jobs (stub LLM)."""

import threading

from mac_live_translator.translation import worker_jobs
from mac_live_translator.translation.reconcile import maybe_finalize
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent
from tests.test_phase04_int_chain import PRE, TPL, mem


class Llm:
    def __init__(self, result="Hôm nay chúng tôi giao hàng."):
        self.calls, self.result = 0, result

    def __call__(self, *a, **k):
        self.calls += 1
        return self.result


def run_job(monkeypatch, memory, words, final, llm=None):
    llm = llm or Llm()
    monkeypatch.setattr(worker_jobs, "translate_stream", llm)
    sched = make_scheduler()
    seg, frag = make_segment(sched, list(words), final=final)
    ev = Events()
    worker_jobs.execute_fragment_job(CFG, sched, seg, frag, ev, threading.Event(), {"translation": 0}, recent(), memory=memory)
    return llm, ev, frag


def test_fragment_job_whole_sentence_uses_chain_and_finalizes_once(monkeypatch):
    m = mem()
    llm, ev, frag = run_job(monkeypatch, m, TPL.split(), TPL)
    assert llm.calls == 0 and frag.tier == "template"
    fin = ev.of("vietnamese_final")
    assert len(fin) == 1 and fin[0]["tier"] == "template" and fin[0]["template_id"] and fin[0]["pack_domain"] == "workplace"
    assert ev.of("vietnamese_partial")[-1]["tier"] == "template"
    assert len(m.session) == 0


def test_mid_sentence_fragment_is_exact_only(monkeypatch):
    llm, ev, frag = run_job(monkeypatch, mem(), PRE.split(), "Good afternoon. Everyone.")
    assert llm.calls == 1 and frag.tier == "llm"  # fragment text equals a preloaded phrase but is not the whole final


def test_llm_result_for_other_text_is_still_committed(monkeypatch):
    m = mem()
    llm, ev, frag = run_job(monkeypatch, m, "We ship the release today.".split(), "We ship the release today.")
    assert llm.calls == 1 and ev.of("vietnamese_final")[0]["tier"] == "llm"
    assert m.lookup("We ship the release today.").tier == "session_exact"


def test_stale_cancelled_fragment_template_hit_emits_nothing(monkeypatch):
    m = mem()
    sched = make_scheduler()
    seg, frag = make_segment(sched, TPL.split(), final=TPL)
    seg.cancelled = True
    ev = Events()
    maybe_finalize(seg, sched, recent(), ev, memory=m)
    assert ev.of("vietnamese_final") == []


def test_speculative_chain_only_for_finished_looking_text(monkeypatch):
    from mac_live_translator.translation.models import SpeculativeJob
    from mac_live_translator.translation.speculative_worker import execute_speculative_job
    m = mem()
    monkeypatch.setattr("mac_live_translator.translation.speculative_worker.translate_stream", lambda *a, **k: "")
    for words, tier in ((PRE.split(), "preloaded_exact"), (["Good", "afternoon"], None)):
        ev, sched = Events(), make_scheduler()
        execute_speculative_job(CFG, sched, SpeculativeJob(1, 1, words, "", 0.0), ev, threading.Event(), m)
        drafts = ev.of("vietnamese_partial")
        assert (drafts[0]["tier"] if drafts else None) == tier
    assert len(m.session) == 0
