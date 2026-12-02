"""Phase 06.2 A: one VI partial per text, stable caption kept, one full-sentence final, PMs guard, job ids."""

import threading
import time

from mac_live_translator.asr.final_path import handle_final
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.pipeline.session_logger import sanitize_event_data
from mac_live_translator.translation import speculative_worker, worker_jobs
from mac_live_translator.translation.models import SpeculativeJob
from mac_live_translator.translation.speculative_worker import execute_speculative_job
from mac_live_translator.translation.worker_jobs import execute_fragment_job
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent

EN = "we ship the release today"
VI = "Hôm nay chúng tôi giao hàng"


def stub(vi):
    def fake(text, model, on_token, stop, **kw):
        on_token(vi)  # the real engine calls on_token once with the whole string
        return vi
    return fake


def run_fragment(seg, frag, sched, ev, monkeypatch, vi=VI):
    monkeypatch.setattr(worker_jobs, "translate_stream", stub(vi))
    sched.high_jobs.clear()
    execute_fragment_job(CFG, sched, seg, frag, ev, threading.Event(), {"translation": 0}, recent())


def test_fragment_emits_one_partial(monkeypatch):  # log: 55 of 110 partials were repeats
    sched = make_scheduler()
    seg, frag = make_segment(sched, EN.split())
    ev = Events()
    run_fragment(seg, frag, sched, ev, monkeypatch)
    assert [d["text"] for d in ev.of("vietnamese_partial")] == [VI]


def test_unchanged_visible_text_is_not_emitted_again(monkeypatch):  # log 1362: stable repeated the draft
    sched = make_scheduler()
    seg, frag = make_segment(sched, EN.split())
    seg.shown_vi = VI
    ev = Events()
    run_fragment(seg, frag, sched, ev, monkeypatch)
    assert ev.of("vietnamese_partial") == [] and ev.of("trace")


def spec(seg, rev):
    return SpeculativeJob(seg.id, rev, "release it today please".split(), "", time.monotonic(), seg=seg)


def draft_texts(seg, sched, monkeypatch, rev=1):
    monkeypatch.setattr(speculative_worker, "translate_stream", stub("phát hành hôm nay"))
    ev = Events()
    execute_speculative_job(CFG, sched, spec(seg, rev), ev, threading.Event(), None)
    return [d["text"] for d in ev.of("vietnamese_partial")], ev


def test_suffix_draft_never_replaces_stable_prefix(monkeypatch):
    sched = make_scheduler()
    seg, frag = make_segment(sched, EN.split())
    frag.status = "translating"
    assert draft_texts(seg, sched, monkeypatch)[0] == []  # prefix still translating: skip
    frag.status, frag.vietnamese = "done", VI
    assert draft_texts(seg, sched, monkeypatch)[0] == [VI + " phát hành hôm nay"]  # composed
    assert draft_texts(seg, sched, monkeypatch)[0] == []  # same visible text again: skip
    seg.shown_vi = ""
    assert draft_texts(seg, sched, monkeypatch, rev=0)[0] == []  # revision moved on: stale


def test_draft_is_emitted_once_with_ids_and_source(monkeypatch):
    sched = make_scheduler()
    seg, _ = make_segment(sched, [])
    seg.fragments.clear()
    texts, ev = draft_texts(seg, sched, monkeypatch)
    assert texts == ["phát hành hôm nay"]
    note = [d for d in ev.of("trace") if d["stage"] == "spec_completed"][0]
    assert note["job_kind"] == "speculative" and note["segment_id"] == seg.id and note["en"] == "release it today please"


def test_final_is_one_full_translation_not_a_stitch(monkeypatch):
    sched = make_scheduler()
    seg, old = make_segment(sched, EN.split()[:3], final=None)
    old.status, old.vietnamese = "done", "Chúng tôi giao"
    ev = Events()
    handle_final(seg, EN, EN.split(), time.monotonic(), sched, recent(), ev, {"translation": 0})
    (frag,) = seg.fragments
    assert frag is not old and frag.english == EN.split() and old.cancel.is_set()
    run_fragment(seg, frag, sched, ev, monkeypatch)
    assert [d["text"] for d in ev.of("vietnamese_final")] == [VI]
    assert seg.finished and not ev.of("translation_incomplete")


def test_exact_existing_fragment_is_reused():
    sched = make_scheduler()
    seg, frag = make_segment(sched, EN.split(), final=None)
    frag.status, frag.vietnamese = "done", VI
    ev = Events()
    handle_final(seg, EN, EN.split(), time.monotonic(), sched, recent(), ev, {"translation": 0})
    assert seg.fragments == [frag] and ev.of("vietnamese_final")[0]["text"] == VI


def test_fragment_events_carry_ids_and_source(monkeypatch):
    sched = make_scheduler()
    seg, frag = make_segment(sched, EN.split())
    ev = Events()
    run_fragment(seg, frag, sched, ev, monkeypatch)
    start = [d for d in ev.of("trace") if d["stage"] == "dequeued"][0]
    assert start["en"] == EN and start["segment_id"] == seg.id and start["job_id"].startswith("fragment-")
    assert "en" not in sanitize_event_data(start, False) and sanitize_event_data(start, True)["en"] == EN
    assert start["text_hash"]  # hash stays when transcripts are off


def test_plural_abbreviation_is_not_a_missing_name():
    en = "We hired a couple more PMs."
    assert check_quality(en, "Chúng tôi đã thuê thêm một vài PM.") is None
    assert check_quality("Thanks to Kenny for that.", "Cảm ơn vì điều đó.") == "proper name missing"
    assert check_quality(en, "Chúng tôi đã thuê thêm một vài người.") == "proper name missing"  # dropped PM still fails
