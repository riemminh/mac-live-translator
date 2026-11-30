"""Exact memory core: normalization, key safety, quality policy, LRU, precedence. No Ollama needed."""

import pytest

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.normalize import normalize, scope_for
from mac_live_translator.memory.quality import check_quality

CTX = "What time is the call?"


def mem(cap=2000) -> TranslationMemory:
    return TranslationMemory("m", cap)


def store(m, en, vi, ctx="", kind="full"):
    assert m.commit(en, vi, ctx, kind, m.generation) == "stored"


def test_normalization_is_conservative():
    assert normalize("cafe\u0301") == "caf\u00e9"
    assert normalize("I  can't \t do it ") == "I can't do it"
    assert normalize("Yes.") != normalize("yes")  # case and punctuation kept


def test_exact_hit_and_miss():
    m = mem()
    store(m, "We ship the release today.", "Hôm nay chúng tôi giao hàng.")
    assert m.lookup("We  ship the release today.").vi == "Hôm nay chúng tôi giao hàng."
    assert m.lookup("We ship the release today.").tier == "session_exact"
    assert m.lookup("We ship the release tomorrow.") is None


@pytest.mark.parametrize("a,b,va,vb", [
    ("I can do it for you.", "I can't do it for you.", "Tôi có thể làm.", "Tôi không thể làm."),
    ("You called me again yesterday.", "I called you again yesterday.", "Hôm qua bạn gọi tôi.", "Hôm qua tôi gọi bạn."),
    ("We need 15 licenses now.", "We need 50 licenses now.", "Cần 15 giấy phép.", "Cần 50 giấy phép."),
    ("John owns it for sure.", "Peter owns it for sure.", "John sở hữu nó.", "Peter sở hữu nó."),
    ("We meet at 3 PM.", "We meet at 3 AM.", "Họp lúc 3 giờ chiều.", "Họp lúc 3 giờ sáng."),
    ("I finished it all yesterday.", "I will finish it all yesterday.", "Tôi đã xong.", "Tôi sẽ xong."),
])
def test_near_miss_pairs_never_collide(a, b, va, vb):
    m = mem()
    store(m, a, va)
    assert m.lookup(b) is None
    store(m, b, vb)
    assert m.lookup(a).vi == va and m.lookup(b).vi == vb


def test_short_reply_needs_context():
    m = mem()
    assert m.commit("Yes.", "Vâng.", "", "full", 0) == "ambiguous without context"
    store(m, "Yes.", "Vâng, đúng.", "Is it done?")
    store(m, "Yes.", "Vâng, có.", "Do you have it?")
    assert m.lookup("Yes.", "Is it done?").vi == "Vâng, đúng."
    assert m.lookup("Yes.", "Do you have it?").vi == "Vâng, có."
    assert m.lookup("Yes.", "Something else") is None
    assert m.lookup("Yes.", "") is None


def test_curated_is_context_independent_only_when_explicit():
    m = mem()
    assert m.verify("Okay.", "Được.", curated=True)
    assert m.lookup("Okay.", "any context").vi == "Được."
    assert not m.verify("Okay.", "Được.")  # no context, not curated: refused


def test_model_namespace_isolated():
    a, b = mem(), TranslationMemory("other")
    store(a, "We ship the release today.", "Hôm nay giao hàng.")
    assert b.lookup("We ship the release today.") is None
    assert scope_for("We ship the release today.", "x") == ""


@pytest.mark.parametrize("en,vi,why", [
    ("We ship the release today.", "", "empty"),
    ("We ship the release today.", "<think>x</think> Giao", "unexpected markup"),
    ("We ship the release today.", "x" * 1001, "too long"),
    ("This is a long English sentence here.", "Ok", "length ratio"),
    ("We ship today", "we ship today.", "untranslated copy"),
    ("We need 15 licenses.", "Cần 50 giấy phép.", "number mismatch"),
    ("I can't do it.", "Tôi có thể làm.", "negation lost"),
    ("Please ask John today.", "Hãy hỏi ai đó hôm nay.", "proper name missing"),
])
def test_quality_policy_rejects(en, vi, why):
    assert check_quality(en, vi) == why
    m = mem()
    assert m.commit(en, vi, "", "full", 0) == why
    assert m.lookup(en) is None


def test_quality_passes_good_pair():
    assert check_quality("Please ask John about 15 licenses.", "Hãy hỏi John về 15 giấy phép.") is None


def test_lru_cap_and_eviction_order():
    m = mem(cap=2)
    store(m, "One thing is right here.", "Một việc ở đây.")
    store(m, "Two things are right here.", "Hai việc ở đây.")
    m.lookup("One thing is right here.")  # refresh one
    store(m, "Three things are right here.", "Ba việc ở đây.")
    assert len(m.session) == 2
    assert m.lookup("Two things are right here.") is None
    assert m.lookup("One thing is right here.") is not None


def test_user_verified_precedence_and_never_overwritten():
    m = mem()
    assert m.verify("We ship the release today.", "Hôm nay chúng tôi giao hàng (đã duyệt).", "x")
    store(m, "We ship the release today.", "Bản dịch máy khác.")
    hit = m.lookup("We ship the release today.")
    assert hit.level == "user_verified" and "đã duyệt" in hit.vi
    m.verify("We ship the release today.", "Bản người dùng mới.")  # equal level: first write kept, deterministic
    assert "đã duyệt" in m.lookup("We ship the release today.").vi


def test_guard_checked_beats_model_generated():
    from mac_live_translator.memory.entry import Entry, MODEL_GENERATED
    m = mem()
    key = m._key("We ship the release today.", "full", "")
    m.session.put(Entry(key, "máy", MODEL_GENERATED))
    m.session.put(Entry(key, "kiểm tra", "guard_checked"))
    assert m.lookup("We ship the release today.").level == "guard_checked"


def test_session_reset_clears_and_fences_inflight_commit():
    m = mem()
    gen = m.generation
    store(m, "We ship the release today.", "Hôm nay giao hàng.")
    m.reset_session()
    assert m.lookup("We ship the release today.") is None
    assert m.commit("We ship tonight.", "Tối nay giao hàng.", "", "full", gen) == "stale generation"
    assert m.lookup("We ship tonight.") is None
