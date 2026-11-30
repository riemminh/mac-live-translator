"""Import/export: same validation as commit, generation fence, scoped round trip."""

import json

import pytest

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.exchange import SCHEMA, apply_import, export_json, preview_import
from mac_live_translator.memory.persistent import PersistentMemory
from tests.test_lifecycle_support import wait_for

GOOD = {"en": "We ship the release today.", "vi": "Hôm nay chúng tôi giao hàng."}
BAD_NEG = {"en": "We do not ship the release today.", "vi": "Hôm nay chúng tôi giao hàng."}
BAD_NUM = {"en": "We have 3 managers and 5 engineers.", "vi": "Chúng tôi có 5 quản lý và 3 kỹ sư."}


def doc(rows):
    return json.dumps({"schema": SCHEMA, "version": 1, "src_lang": "en", "tgt_lang": "vi", "entries": rows})


def test_quality_failures_are_reported_in_preview_and_not_stored():
    m = TranslationMemory("m")
    p = preview_import(doc([GOOD, BAD_NEG, BAD_NUM]), m)
    assert p.ok and len(p.entries) == 1 and len(p.rejected) == 2
    assert "negation lost" in p.rejected[0] and "number mismatch" in p.rejected[1]
    assert apply_import(p, m) == 1
    assert m.lookup(BAD_NEG["en"]) is None and m.lookup(BAD_NUM["en"]) is None


def test_quality_failures_are_rejected_even_when_confirmed_verified():
    m = TranslationMemory("m")
    p = preview_import(doc([{**BAD_NEG, "verified": True}]), m)
    assert apply_import(p, m, confirm_verified=True) == 0 and len(m.session) == 0


@pytest.mark.parametrize("how", ["reset_session", "clear_persistent", "disable_persistent"])
def test_stale_preview_is_not_applied_after_reset_clear_disable(how, tmp_path):
    pm = PersistentMemory(str(tmp_path / "m.db"), "m", lambda s: None)
    m = TranslationMemory("m", persistent=pm)
    p = preview_import(doc([{**GOOD, "verified": True}]), m)
    getattr(m, how)()
    assert apply_import(p, m, confirm_verified=True) == 0
    assert m.lookup(GOOD["en"]) is None and len(m.session) == 0
    m.close()


def test_fresh_preview_after_reset_applies():
    m = TranslationMemory("m")
    m.reset_session()
    assert apply_import(preview_import(doc([GOOD]), m), m) == 1


def test_import_with_ambiguous_unscoped_row_is_rejected():
    m = TranslationMemory("m")
    p = preview_import(doc([{"en": "Yes.", "vi": "Vâng.", "scope": ""}]), m)
    assert p.ok and not p.entries and "ambiguous" in p.rejected[0]


def _round_trip(src, tmp_path, include_session=True):
    out = tmp_path / "x.json"
    export_json(src, str(out), include_session=include_session)
    dst = TranslationMemory("m")
    p = preview_import(out.read_text(encoding="utf-8"), dst)
    return dst, p, json.loads(out.read_text(encoding="utf-8"))


@pytest.mark.parametrize("verified", [False, True])
def test_scoped_round_trip_hits_same_context_only(verified, tmp_path):
    src = TranslationMemory("m")
    ctx = "Do you agree with the plan?"
    src.commit("Yes, I do.", "Vâng, tôi đồng ý.", ctx, "full", 0)
    if verified:
        assert src.approve("Yes, I do.", ctx)
    dst, p, data = _round_trip(src, tmp_path)
    assert data["entries"][0]["scope"] not in ("", "*") and data["entries"][0]["verified"] is verified
    assert p.ok and not p.rejected
    assert apply_import(p, dst, confirm_verified=verified) == 1
    hit = dst.lookup("Yes, I do.", ctx)
    assert hit.vi == "Vâng, tôi đồng ý." and hit.level == ("user_verified" if verified else "model_generated")
    assert dst.lookup("Yes, I do.", "A different question?") is None
    assert dst.lookup("Yes, I do.") is None


@pytest.mark.parametrize("verified", [False, True])
def test_unscoped_round_trip(verified, tmp_path):
    src = TranslationMemory("m")
    src.commit(GOOD["en"], GOOD["vi"], "", "full", 0)
    if verified:
        src.approve(GOOD["en"])
    dst, p, data = _round_trip(src, tmp_path)
    assert data["entries"][0]["scope"] == ""
    assert apply_import(p, dst, confirm_verified=verified) == 1
    assert dst.lookup(GOOD["en"]).level == ("user_verified" if verified else "model_generated")


def test_scope_must_match_text_kind():
    m = TranslationMemory("m")
    p = preview_import(doc([{**GOOD, "scope": "0123456789abcdef"}]), m)  # scope on a long, unambiguous sentence
    assert not p.entries and "scope" in p.rejected[0]


def test_export_merges_persistent_and_session_without_duplicates(tmp_path):
    pm = PersistentMemory(str(tmp_path / "m.db"), "m", lambda s: None)
    m = TranslationMemory("m", persistent=pm)
    m.commit(GOOD["en"], GOOD["vi"], "", "full", 0)
    m.approve(GOOD["en"])
    assert wait_for(lambda: len(pm._index) == 1)
    assert export_json(m, str(tmp_path / "o.json"), include_session=True) == 1
    m.close()


def test_foreign_model_output_requires_explicit_user_verification():
    memory = TranslationMemory("envit5-ct2-int8")
    packet = json.loads(doc([GOOD, {**GOOD, "verified": True}]))
    packet["model"] = "translategemma:4b"
    preview = preview_import(json.dumps(packet), memory)
    assert len(preview.rejected) == 1
    assert apply_import(preview, memory) == 0
    assert apply_import(preview, memory, confirm_verified=True) == 1
    assert memory.lookup(GOOD["en"]).level == "user_verified"


def test_persistent_import_evicts_old_session_shadow_and_keeps_approved_duplicates(tmp_path):
    from mac_live_translator.memory.manage import import_rows, modify

    memory = TranslationMemory("m", persistent=PersistentMemory(str(tmp_path / "m.db"), "m", lambda _: None))
    assert memory.commit(GOOD["en"], GOOD["vi"], "", "full", memory.generation) == "stored"
    old, = memory.session.entries()
    modify(memory, "Session", old, "Bản nháp do tôi chỉnh.")
    vi = "Chúng tôi giao bản phát hành hôm nay."
    raw = doc([{**GOOD, "vi": vi, "verified": True}])
    assert import_rows(memory, "Persistent", preview_import(raw, memory), True) == 1
    assert memory.session.entries() == []
    hit = memory.lookup(GOOD["en"])
    assert (hit.vi, hit.tier) == (vi, "persistent_exact")
    assert import_rows(memory, "Persistent", preview_import(raw, memory), True) == 0
    memory.close()
