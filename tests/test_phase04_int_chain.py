"""Phase 04 integration: exact > preloaded > template > LLM, near-miss safety, namespace versioning."""

import threading
from types import SimpleNamespace

import pytest

from mac_live_translator.memory.chain import Chain, build_chain, combine_tiers
from mac_live_translator.memory.engine import TranslationMemory, build_memory
from mac_live_translator.memory.persistent import PersistentMemory
from mac_live_translator.memory.versioning import namespace_policy
from mac_live_translator.translation import worker_jobs
from mac_live_translator.translation.reconcile import maybe_finalize
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent, wait_for

ALL = ("daily", "interview", "workplace", "software")
PRE = " ".join(["Good", "afternoon."])  # built, not a literal: preloaded sentences must not appear in tests
CAN, CANT = " ".join(["I", "can", "hear", "you."]), " ".join(["I", "can't", "hear", "you."])
TPL = "The meeting starts at 3 PM."


def cfg(**kw):
    base = dict(memory_domains=ALL, memory_templates=True, memory_preloaded=True)
    return SimpleNamespace(**{**base, **kw})


def mem(**kw):
    return TranslationMemory("m", chain=build_chain(cfg(**kw), lambda *_: None))


def test_preloaded_hit_is_tiered_and_read_only():
    m = mem()
    hit = m.lookup(PRE, kinds=("full",))
    assert hit.tier == "preloaded_exact" and hit.meta["pack_domain"] == "daily" and hit.level == "guard_checked"
    assert len(m.session) == 0
    assert m.lookup(PRE[:-1], kinds=("full",)) is None  # no punctuation folding
    assert m.lookup(PRE.lower(), kinds=("full",)) is None


def test_template_hit_slots_and_not_cached():
    m = mem()
    pm, am = m.lookup(TPL), m.lookup("The meeting starts at 3 AM.", kinds=("full",))
    assert m.lookup(TPL, kinds=("full",)).tier == "template" and m.lookup(TPL, kinds=("full",)).meta["template_id"]
    assert pm is None  # default kinds = fragment+full: never the full-text tiers
    assert "3 giờ sáng" in am.vi and "chiều" not in am.vi  # phase05: localized AM/PM
    assert len(m.session) == 0  # template results are not stored anywhere


@pytest.mark.parametrize("text", [
    "We can't deploy today.", CAN[:-1] + " now.", "The meeting starts at 25 PM.", "The meeting starts at 3 PM today.",
    "We need fifteen days today please.", "The meeting doesn't start at 3 AM. Really.",
])
def test_unsafe_or_unknown_falls_to_llm(text):
    assert mem().lookup(text, kinds=("full",)) is None


def test_near_miss_never_returns_the_neighbour_translation():
    m = mem()
    a, b = m.lookup(CAN, kinds=("full",)), m.lookup(CANT, kinds=("full",))
    assert a.vi != b.vi
    t3, t5 = m.lookup("The meeting starts at 3 PM.", kinds=("full",)), m.lookup("The meeting starts at 5 PM.", kinds=("full",))
    neg = m.lookup("The meeting doesn't start at 3 PM.", kinds=("full",))
    assert len({t3.vi, t5.vi, neg.vi}) == 3
    d15, d50 = (m.lookup(f"It will take {n} days.", kinds=("full",)) for n in (15, 50))
    assert "15" in d15.vi and "50" not in d15.vi and "50" in d50.vi


def test_exact_precedence():
    m = mem()
    assert m.commit(TPL, "Họp lúc 3 PM nhé.", "", "full", m.generation) == "stored"
    assert m.lookup(TPL, kinds=("full",)).tier == "template"  # weak model output loses to the guarded template
    assert m.verify(TPL, "Bản của người dùng.")
    assert m.lookup(TPL, kinds=("full",)).vi == "Bản của người dùng."  # user_verified beats template
    assert m.lookup(TPL, kinds=("full",)).tier == "session_exact"
    assert m.verify(PRE, "Bản người dùng.", curated=True)
    assert m.lookup(PRE, kinds=("full",)).vi == "Bản người dùng."  # and beats preloaded


def test_switches_and_domains():
    assert mem(memory_preloaded=False).lookup(PRE, kinds=("full",)) is None
    assert mem(memory_templates=False).lookup(TPL, kinds=("full",)) is None
    assert mem(memory_domains=()).lookup(PRE, kinds=("full",)) is None
    no_daily = mem(memory_domains=("interview", "workplace", "software"))
    assert no_daily.lookup(PRE, kinds=("full",)) is None
    assert mem().lookup(PRE, kinds=("full",)).tier == "preloaded_exact"  # back on


def test_broken_data_disables_only_that_tier(monkeypatch):
    errs = Events()
    import mac_live_translator.preloaded as pre
    monkeypatch.setattr(pre, "load_preloaded", lambda d: (_ for _ in ()).throw(ValueError("bad pack")))
    chain = build_chain(cfg(), errs)
    assert chain.preloaded is None and chain.template_domains is not None
    assert errs.of("error")[0]["fatal"] is False


def test_policy_changes_with_every_input():
    base = build_chain(cfg(), lambda *_: None).policy
    assert base == build_chain(cfg(), lambda *_: None).policy and base != 1
    assert build_chain(cfg(memory_domains=ALL[:3]), lambda *_: None).policy != base
    assert build_chain(cfg(memory_preloaded=False), lambda *_: None).policy != base
    assert build_chain(cfg(memory_templates=False), lambda *_: None).policy != base
    assert namespace_policy("t1", "p1") != namespace_policy("t2", "p1") != namespace_policy("t2", "p2")
    assert namespace_policy(None, None) != 1  # TranslateGemma-era policy 1 is unreachable


def open_persist(path, chain):
    pm = PersistentMemory(str(path), "m", lambda s: None, policy=chain.policy)
    return TranslationMemory("m", persistent=pm, chain=chain)


def test_old_namespace_user_verified_carried_and_row_kept(tmp_path):
    import sqlite3
    db, text = tmp_path / "m.db", "We ship the release today."
    c1 = Chain(None, frozenset(ALL), "tpl-v1")
    m = open_persist(db, c1)
    m.commit(text, "Hôm nay chúng tôi giao hàng.", "", "full", m.generation)
    assert m.approve(text)
    assert m.lookup(text).tier == "session_exact"
    m.close()
    c2 = Chain(None, frozenset(ALL), "tpl-v2")  # template set version bump
    m2 = open_persist(db, c2)
    assert wait_for(lambda: m2.lookup(text) is not None)  # user_verified is the user's own text: carried over
    m2.close()
    assert sqlite3.connect(db).execute("SELECT COUNT(*) FROM entries WHERE deleted=0").fetchone()[0] == 1  # kept
    m3 = open_persist(db, c1)
    assert wait_for(lambda: m3.lookup(text) is not None) and m3.lookup(text).tier == "persistent_exact"
    m3.close()


def test_preloaded_and_templates_never_reach_the_store_or_survive_clear(tmp_path):
    import sqlite3
    db = tmp_path / "m.db"
    m = open_persist(db, build_chain(cfg(), lambda *_: None))
    for t in (PRE, TPL):
        assert m.lookup(t, kinds=("full",)) is not None
    m.clear_persistent()
    assert m.lookup(PRE, kinds=("full",)).tier == "preloaded_exact"
    m.close()
    assert sqlite3.connect(db).execute("SELECT COUNT(*) FROM entries").fetchone()[0] == 0


def test_build_memory_persistent_off_by_default():
    c = SimpleNamespace(memory_enabled=True, translation_model="m", **vars(cfg()))
    assert build_memory(c, lambda *_: None).persistent is None


def test_combine_tiers():
    assert combine_tiers({"llm", "template"}) == "llm" and combine_tiers({"template", "session_exact"}) == "template"
    assert combine_tiers({"preloaded_exact", "session_exact"}) == "preloaded_exact" and combine_tiers(set()) == "llm"


def test_short_full_sentence_uses_template_but_reply_opener_does_not():
    m = mem()
    hit = m.lookup("We need 15 days.", kinds=("full",))
    assert hit.tier == "template" and "15" in hit.vi
    assert m.lookup("Yes, we need 15 days.", kinds=("full",)) is None  # reply opener: LLM
    assert m.lookup("So we need 15 days.", kinds=("full",)) is None


@pytest.mark.parametrize("text", ["You need 15 days.", "They need 15 days.", "We need 15 days now.", "We need 15 day."])
def test_short_template_near_misses_fall_to_llm(text):
    assert mem().lookup(text, kinds=("full",)) is None  # subject swap, extra token, wrong unit form


def test_short_template_slots_and_negation_stay_distinct():
    m = mem()
    v15, v50, neg = (m.lookup(t, kinds=("full",)).vi for t in ("We need 15 days.", "We need 50 days.", "We don't need 15 days."))
    assert "15" in v15 and "50" not in v15 and "50" in v50
    assert "không" in neg and "không" not in v15


def test_reconcile_keeps_template_meta():
    ev = Events()
    sched = make_scheduler()
    seg, _ = make_segment(sched, ["Hi"], "Hi")
    for f in seg.fragments:
        f.status = "done"
    seg.reconciled = True
    maybe_finalize(seg, sched, recent(), ev, reconciled_text="x", tier="template", tier_meta={"template_id": "t1"})
    assert ev.of("vietnamese_final")[0]["template_id"] == "t1"
