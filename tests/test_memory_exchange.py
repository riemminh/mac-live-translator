"""JSON import/export validation, limits, preview and trust marking."""

import json

import pytest

from mac_live_translator.memory import exchange
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.exchange import SCHEMA, apply_import, export_json, preview_import


def doc(entries, **over):
    base = {"schema": SCHEMA, "version": 1, "src_lang": "en", "tgt_lang": "vi", "entries": entries}
    return json.dumps({**base, **over})


ROW = {"en": "We ship the release today.", "vi": "Hôm nay giao hàng."}


@pytest.mark.parametrize("raw", [
    "not json", "[]", doc([], schema="x"), doc([], version=2), doc([], tgt_lang="fr"), doc("nope"),
])
def test_malformed_import_is_rejected_and_stores_nothing(raw):
    m = TranslationMemory("m")
    p = preview_import(raw, m)
    assert not p.ok and apply_import(p, m) == 0 and len(m.session) == 0


def test_bad_rows_are_reported():
    m = TranslationMemory("m")
    p = preview_import(doc([ROW, {"en": 1, "vi": "x"}, {"en": "a b c", "vi": ""}, {**ROW, "scope": "zzz"}]), m)
    assert len(p.errors) == 3 and not p.ok


def test_size_and_count_limits(monkeypatch):
    m = TranslationMemory("m")
    monkeypatch.setattr(exchange, "MAX_ENTRIES", 2)
    assert not preview_import(doc([ROW] * 3), m).ok
    monkeypatch.setattr(exchange, "MAX_BYTES", 10)
    assert not preview_import(doc([ROW]), m).ok
    monkeypatch.setattr(exchange, "MAX_BYTES", 10**6)
    long = {"en": "x " * 600, "vi": "y"}
    assert not preview_import(doc([long]), m).ok


def test_preview_is_a_dry_run_and_counts_duplicates():
    m = TranslationMemory("m")
    p = preview_import(doc([ROW, ROW]), m)
    assert p.ok and len(p.entries) == 1 and p.duplicates == 1
    assert len(m.session) == 0 and m.lookup("We ship the release today.") is None


def test_imports_are_unverified_unless_confirmed():
    m = TranslationMemory("m")
    rows = [{**ROW, "verified": True}]
    apply_import(preview_import(doc(rows), m), m)
    assert m.lookup("We ship the release today.").level == "model_generated"
    m2 = TranslationMemory("m")
    apply_import(preview_import(doc(rows), m2), m2, confirm_verified=True)
    assert m2.lookup("We ship the release today.").level == "user_verified"


def test_import_never_overwrites_user_verified():
    m = TranslationMemory("m")
    m.verify("We ship the release today.", "Bản người dùng.")
    apply_import(preview_import(doc([{**ROW, "verified": True}]), m), m, confirm_verified=True)
    assert m.lookup("We ship the release today.").vi == "Bản người dùng."


def test_unconfirmed_curated_scope_is_not_context_independent():
    m = TranslationMemory("m")
    apply_import(preview_import(doc([{"en": "Okay.", "vi": "Được.", "scope": "*"}]), m), m)
    assert m.lookup("Okay.", "any context") is None


def test_export_is_explicit_and_round_trips(tmp_path):
    m = TranslationMemory("m")
    m.commit(ROW["en"], ROW["vi"], "", "full", 0)
    out = tmp_path / "out.json"
    assert not out.exists()
    assert export_json(m, str(out), include_session=True) == 1
    m2 = TranslationMemory("m")
    p = preview_import(out.read_text(encoding="utf-8"), m2)
    assert p.ok and apply_import(p, m2) == 1
