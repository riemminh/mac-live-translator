"""Phase 06.1 E2: engine namespace, stitched validation, repeats, tense, clock spacing, revision-before-partial."""

import pytest

from mac_live_translator.gui.state import UiState
from mac_live_translator.memory import versioning
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.translation.models import Fragment
from mac_live_translator.translation.reconcile import maybe_finalize
from mac_live_translator.translation.reconcile_stitch import stitch
from tests.test_lifecycle_support import Events, make_scheduler, make_segment, recent


def test_engine_namespace_changes_policy(monkeypatch):
    old = versioning.namespace_policy(None, None)
    monkeypatch.setattr(versioning, "ENGINE_NAMESPACE", "other-engine@1")
    assert versioning.namespace_policy(None, None) != old != 1


@pytest.mark.parametrize("en,vi", [
    ("It is very very good.", "Nó rất rất tốt."),
    ("He said no no no.", "Anh ấy nói không không không."),
    ("We had had enough.", "Chúng tôi đã đủ rồi."),
    ("Okay, bye bye.", "Được rồi, tạm biệt tạm biệt."),
])
def test_intentional_repeats_pass(en, vi):
    assert check_quality(en, vi) is None


def test_garbage_loop_without_source_repeat_fails():
    assert check_quality("We ship the release today.", "Chúng tôi giao hoàn thành hoàn thành hôm nay.") == "repeated words"
    assert check_quality("It is very good.", "Nó rất rất tốt.") == "repeated words"


def test_stitch_keeps_source_repeat_but_trims_artifact():
    assert stitch(["Không không", "không không"], "no no no no") == "Không không không không"
    assert stitch(["Chúng tôi giao hoàn thành", "hoàn thành bản mới"], "we ship the new release") == "Chúng tôi giao hoàn thành bản mới"


@pytest.mark.parametrize("en,vi", [
    ("Good morning, thank you all for joining this call.", "Chào buổi sáng, cảm ơn mọi người đã tham gia cuộc gọi này."),
    ("Thank you, that was all I need for today.", "Cảm ơn, đó là tất cả những gì tôi cần cho hôm nay."),
    ("We will ship the release.", "Chúng tôi giao bản phát hành."),
])
def test_tense_false_positives_pass(en, vi):
    assert check_quality(en, vi) is None


def test_tense_real_contradiction_still_fails():
    assert check_quality("We shipped it yesterday.", "Hôm qua chúng tôi sẽ giao nó.") == "tense added"


def test_clock_spacing_tolerated_but_number_errors_fail():
    assert check_quality("The call is at 3:30 PM.", "Cuộc gọi lúc 3: 30 chiều.") is None
    assert check_quality("The call is at 3:30 PM.", "Cuộc gọi lúc 4: 30 chiều.") == "number mismatch"
    assert check_quality("The call is at 3:30 PM.", "Cuộc gọi lúc 3: 40 chiều.") == "number mismatch"


def two_frag(tier: str, vi1: str, vi2: str):
    sched = make_scheduler()
    en = "we ship the release today"
    seg, f1 = make_segment(sched, en.split()[:3], final=en)
    f1.status, f1.vietnamese, f1.tier = "done", vi1, tier
    f2 = Fragment(2, en.split()[3:], "", 0.0)
    f2.status, f2.vietnamese, f2.tier = "done", vi2, tier
    seg.fragments.append(f2)
    return sched, seg


@pytest.mark.parametrize("tier", ["session_exact", "persistent_exact", "preloaded_exact", "template"])
def test_stitched_cache_tier_result_is_validated(tier):  # fails pre-fix: only tier "llm" was checked
    sched, seg = two_frag(tier, "Chúng tôi giao bản phát hành", "hôm nay hôm nay")
    ev = Events()
    maybe_finalize(seg, sched, recent(), ev)
    assert ev.of("translation_incomplete") and ev.of("vietnamese_final")[0]["incomplete"]
    sched, seg = two_frag(tier, "Chúng tôi giao bản phát hành", "hôm nay")
    ev = Events()
    maybe_finalize(seg, sched, recent(), ev)
    assert not ev.of("translation_incomplete")


def test_revision_before_partial_is_buffered_not_dropped_or_misapplied():
    ui = UiState(clock=lambda: 1.0)
    ui.start_session(1)
    for i in (1, 2):
        ui.apply_event("english_final", {"id": i, "text": "a b", "session": 1, "latency": 0.1})
    ui.apply_event("translation_revision", {"id": 1, "revision": 3, "preview": "bản mới", "session": 1})
    assert ui.snapshot().caption.pair_vi == ""  # nothing to show yet, nothing leaked to segment 2
    ui.apply_event("vietnamese_partial", {"id": 1, "text": "bản cũ", "status": "draft", "revision": 1, "session": 1, "latency": 1.0})
    snap = ui.snapshot().caption
    assert (snap.pair_id, snap.pair_vi) == (1, "bản mới")
    ui.apply_event("vietnamese_partial", {"id": 1, "text": "muộn", "status": "stable", "revision": 2, "session": 1, "latency": 1.0})
    assert ui.snapshot().caption.pair_vi == "bản mới"  # older partial after the revision stays out


def test_pending_revision_fences_even_a_final_or_incomplete_before_partial():
    ui = UiState()
    ui.start_session(1)
    ui.apply_event("english_final", {"id": 1, "text": "New sentence"})
    ui.apply_event("translation_revision", {"id": 1, "revision": 3, "preview": "Mới"})
    for kind in ("vietnamese_final", "translation_incomplete"):
        for revision in ({}, {"revision": 2}):
            assert ui.apply_event(kind, {"id": 1, "text": "Cũ", **revision}).discarded
    assert not ui.history.rows and not ui.snapshot().banner
    ui.apply_event("vietnamese_final", {"id": 1, "text": "Mới", "revision": 3})
    assert ui.history.rows[0].vi == "Mới"
