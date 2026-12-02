"""Shared finalization: full source coverage, exact lookup first, stop/cancel fences, speculative cache."""

import threading
import time

from mac_live_translator.asr.final_path import handle_final
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.translation import speculative_worker
from mac_live_translator.translation.models import Fragment, SpeculativeJob
from mac_live_translator.translation.reconcile import maybe_finalize, source_covered
from mac_live_translator.translation.speculative_worker import execute_speculative_job
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent

EN = "we ship the release today"
VI = "Hôm nay chúng tôi giao hàng"


def done_seg(words, final=EN, vi="Hôm nay chúng tôi giao hàng"):
    sched = make_scheduler()
    seg, frag = make_segment(sched, list(words), final=final)
    frag.status, frag.vietnamese = "done", vi
    return sched, seg, frag


def fin(sched, seg, mem, **kw):
    ev = Events()
    maybe_finalize(seg, sched, recent(), ev, memory=mem, **kw)
    return ev


def test_source_covered_rules():
    _, seg, frag = done_seg(EN.split())
    assert source_covered(seg)
    frag.english = ["we", "ship", "the", "release"]  # gap: last word missing
    assert not source_covered(seg)
    frag.english = EN.split()
    seg.fragments.append(Fragment(2, ["today"], "", 0.0))  # overlap
    assert not source_covered(seg)
    frag.english = ["ship", "we", "the", "release", "today"]  # same words, wrong order
    seg.fragments.pop()
    assert not source_covered(seg)


def test_gap_with_matching_word_count_is_not_committed():
    # Old check compared word COUNTS: 5 words in fragments, 5 in final, but not the same words.
    sched, seg, frag = done_seg(["we", "ship", "a", "release", "today"])
    mem = TranslationMemory("m")
    frag.mem_gen = mem.generation
    ev = fin(sched, seg, mem)
    assert ev.of("vietnamese_final") and mem.lookup(EN, "", ("full",)) is None


def test_complete_final_is_committed():
    sched, seg, frag = done_seg(EN.split())
    mem = TranslationMemory("m")
    fin(sched, seg, mem)
    assert mem.lookup(EN, "", ("full",)) is not None


def test_mixed_generations_not_committed():
    sched, seg, frag = done_seg(EN.split()[:3], vi="Chúng tôi giao")
    second = Fragment(2, EN.split()[3:], "", 0.0)
    second.status, second.vietnamese = "done", "hàng hôm nay"
    seg.fragments.append(second)
    mem = TranslationMemory("m")
    frag.mem_gen, second.mem_gen = 0, 1
    fin(sched, seg, mem)
    assert mem.lookup(EN, "", ("full",)) is None


def test_stop_and_cancel_emit_and_commit_nothing():
    mem = TranslationMemory("m")
    sched, seg, frag = done_seg(EN.split())
    stop = threading.Event()
    stop.set()
    ev = fin(sched, seg, mem, stop=stop)
    assert ev.items == [] and not seg.finished and mem.lookup(EN, "", ("full",)) is None
    sched, seg, frag = done_seg(EN.split())
    seg.cancelled = True
    assert fin(sched, seg, mem).items == []


def test_exact_full_hit_used_before_fragments_and_not_recommitted():
    mem = TranslationMemory("m")
    mem.verify(EN, "Bản đã duyệt", "")
    sched, seg, frag = done_seg(EN.split())
    ev = fin(sched, seg, mem)
    out = ev.of("vietnamese_final")[0]
    assert out["text"] == "Bản đã duyệt" and out["tier"] == "session_exact"


def test_handle_final_without_remainder_finalizes_with_memory():
    sched, seg, frag = done_seg(EN.split())
    seg.final_english = None
    seg.previous = EN
    mem = TranslationMemory("m")
    ev = Events()
    handle_final(seg, EN, EN.split(), time.monotonic(), sched, recent(), ev, {"translation": 0}, None, mem)
    assert ev.of("vietnamese_final") and mem.lookup(EN, "", ("full",)) is not None


def test_handle_final_replaces_prefix_with_one_full_fragment():
    sched, seg, frag = done_seg(EN.split()[:3], final=None)
    ev = Events()
    handle_final(seg, EN, EN.split(), time.monotonic(), sched, recent(), ev, {"translation": 0})
    assert ev.of("coverage") and not ev.of("vietnamese_final")
    assert [f.english for f in seg.fragments] == [EN.split()] and frag.cancel.is_set()
    assert source_covered(seg)


def spec_job():
    return SpeculativeJob(1, 3, EN.split(), "", time.monotonic())


def test_speculative_exact_hit_skips_llm_and_is_draft(monkeypatch):
    calls = []
    monkeypatch.setattr(speculative_worker, "translate_stream", lambda *a, **k: calls.append(1) or "x")
    mem = TranslationMemory("m")
    mem.verify(EN, VI, "")
    ev = Events()
    execute_speculative_job(CFG, make_scheduler(), spec_job(), ev, threading.Event(), mem)
    out = ev.of("vietnamese_partial")
    assert not calls and out[0]["tier"] == "session_exact" and out[0]["is_draft"] and out[0]["revision"] == 3
    assert out[0]["text"] == VI


def test_speculative_llm_draft_never_committed_and_cancel_fenced(monkeypatch):
    mem = TranslationMemory("m")
    monkeypatch.setattr(speculative_worker, "translate_stream", lambda t, m, on, cancel, **k: "Bản nháp")
    ev = Events()
    execute_speculative_job(CFG, make_scheduler(), spec_job(), ev, threading.Event(), mem)
    assert ev.of("vietnamese_partial")[0]["tier"] == "llm" and mem.lookup(EN, "") is None
    job, ev2 = spec_job(), Events()
    job.cancel_event.set()
    execute_speculative_job(CFG, make_scheduler(), job, ev2, threading.Event(), mem)
    stop = threading.Event()
    stop.set()
    execute_speculative_job(CFG, make_scheduler(), spec_job(), ev2, stop, mem)
    assert ev2.items == []


def test_speculative_stop_during_stream_emits_nothing_after_stop(monkeypatch):
    stop = threading.Event()

    def llm(t, m, on, cancel, **k):
        stop.set()
        on("nháp")
        return "nháp"

    monkeypatch.setattr(speculative_worker, "translate_stream", llm)
    ev = Events()
    execute_speculative_job(CFG, make_scheduler(), spec_job(), ev, stop)
    assert ev.items == []


def test_commit_skipped_when_stop_arrives_before_commit():
    sched, seg, frag = done_seg(EN.split())
    mem = TranslationMemory("m")
    stop = threading.Event()
    orig = mem.commit
    mem.commit = lambda *a, **k: orig(*a, **k)
    ev = Events()

    def emit(kind, data):
        ev(kind, data)
        if kind == "vietnamese_final":
            stop.set()  # Stop lands between the final emit and the commit

    maybe_finalize(seg, sched, recent(), emit, memory=mem, stop=stop)
    assert mem.lookup(EN, "", ("full",)) is None
