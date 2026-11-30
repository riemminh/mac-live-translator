"""Preloaded packs: loading, validation errors, duplicates, versioning, lookup policy."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mac_live_translator.preloaded import PreloadedError, load_preloaded

DOMAINS = {"daily", "interview", "software", "workplace"}


def pack(domain: str = "d", entries: list | None = None, **over: object) -> dict:
    e = entries if entries is not None else [good("Good morning.", "Chào buổi sáng.")]
    return {"schema_version": 1, "pack_version": 1, "domain": domain, "entries": e, **over}


def good(en: str, vi: str, **over: object) -> dict:
    return {"en": en, "vi": vi, "context_independent": True, "provenance": "curated", "source": "authored-by-project", **over}


def write(tmp: Path, name: str, data: object) -> None:
    (tmp / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")


def test_all_domains_load_with_enough_entries() -> None:
    s = load_preloaded()
    assert set(s.domains) == DOMAINS and not s.duplicates
    for d in DOMAINS:
        assert sum(e.domain == d for e in s.entries) >= 40


def test_disabled_domain_entries_absent() -> None:
    only = load_preloaded(frozenset({"daily"}))
    assert {e.domain for e in only.entries} == {"daily"}
    assert only.lookup("Let's do a code review.") is None
    assert load_preloaded().lookup("Let's do a code review.").domain == "software"
    assert load_preloaded(frozenset()).entries == ()


def test_unknown_domain_raises() -> None:
    with pytest.raises(PreloadedError, match="unknown domain"):
        load_preloaded(frozenset({"nope"}))


def test_version_changes_with_domains_and_pack_version(tmp_path: Path) -> None:
    write(tmp_path, "a", pack("a"))
    write(tmp_path, "b", pack("b", [good("Good evening.", "Chào buổi tối.")]))
    both = load_preloaded(None, tmp_path).version
    assert both != load_preloaded(frozenset({"a"}), tmp_path).version
    write(tmp_path, "a", pack("a", pack_version=2))
    assert load_preloaded(None, tmp_path).version != both
    assert load_preloaded(None, tmp_path).version == load_preloaded(None, tmp_path).version


def test_conflicting_duplicate_across_domains_is_error(tmp_path: Path) -> None:
    write(tmp_path, "a", pack("a"))
    write(tmp_path, "b", pack("b", [good("Good morning.", "Chúc buổi sáng.")]))
    with pytest.raises(PreloadedError, match="conflicting duplicate"):
        load_preloaded(None, tmp_path)
    assert load_preloaded(frozenset({"a"}), tmp_path).entries  # disabled pack is not validated


def test_conflict_inside_one_pack_is_error(tmp_path: Path) -> None:
    write(tmp_path, "a", pack("a", [good("Good morning.", "Chào buổi sáng."), good("Good  morning.", "Chúc buổi sáng.")]))
    with pytest.raises(PreloadedError, match="conflicting duplicate"):
        load_preloaded(None, tmp_path)


def test_identical_duplicate_is_reported_and_kept_once(tmp_path: Path) -> None:
    write(tmp_path, "a", pack("a"))
    write(tmp_path, "b", pack("b"))
    s = load_preloaded(None, tmp_path)
    assert len(s.entries) == 1 and len(s.duplicates) == 1


@pytest.mark.parametrize("bad,msg", [
    (good("Good morning.", "Chào buổi sáng.", provenance="scraped"), "provenance"),
    ({k: v for k, v in good("Good morning.", "Chào buổi sáng.").items() if k != "provenance"}, "provenance"),
    (good("Good morning.", "Chào buổi sáng.", source=""), "source"),
    (good("Good morning.", "Chào buổi sáng.", context_independent=False), "context_independent"),
    (good("Good morning.", "  "), "must not be empty"),
    (good("", "Chào."), "must not be empty"),
    (good("Good morning.", 5), "strings"),
    ("text", "must be an object"),
])
def test_entry_errors_are_clear(tmp_path: Path, bad: object, msg: str) -> None:
    write(tmp_path, "d", pack("d", [bad]))
    with pytest.raises(PreloadedError, match=msg):
        load_preloaded(None, tmp_path)


@pytest.mark.parametrize("over,msg", [
    ({"schema_version": 2}, "schema_version"), ({"pack_version": 0}, "pack_version"),
    ({"pack_version": True}, "pack_version"), ({"domain": "Bad Name"}, "domain"), ({"entries": []}, "entries"),
])
def test_pack_errors_are_clear(tmp_path: Path, over: dict, msg: str) -> None:
    write(tmp_path, "d", pack(**{"domain": "d", **over}))
    with pytest.raises(PreloadedError, match=msg):
        load_preloaded(None, tmp_path)


def test_domain_must_match_file_name_and_json_must_parse(tmp_path: Path) -> None:
    write(tmp_path, "d", pack("other"))
    with pytest.raises(PreloadedError, match="does not match"):
        load_preloaded(None, tmp_path)
    (tmp_path / "d.json").write_text("{oops", encoding="utf-8")
    with pytest.raises(PreloadedError, match="cannot read"):
        load_preloaded(None, tmp_path)


@pytest.mark.parametrize("en,vi,msg", [
    ("We need 15 days.", "Chúng ta cần 15 ngày.", "templates"),
    ("The meeting is on Friday.", "Cuộc họp vào thứ sáu.", "templates"),
    ("Let's meet at noon.", "Hãy gặp lúc trưa.", "templates"),
    ("Yes.", "Vâng.", "context-dependent"),
    ("Okay, let's start.", "Được, bắt đầu.", "context-dependent"),
    ("I can do it.", "Tôi không thể làm.", "quality gate"),
    ("Good morning.", "<think>x</think>", "quality gate"),
])
def test_unsafe_entries_rejected(tmp_path: Path, en: str, vi: str, msg: str) -> None:
    write(tmp_path, "d", pack("d", [good(en, vi)]))
    with pytest.raises(PreloadedError, match=msg):
        load_preloaded(None, tmp_path)


def test_lookup_is_exact_after_normalization() -> None:
    s = load_preloaded()
    assert s.lookup("Thank you very much.").vi == "Cảm ơn bạn rất nhiều."
    assert s.lookup("  Thank   you very much.  ") is not None  # whitespace only
    assert s.lookup("thank you very much.") is None  # case kept
    assert s.lookup("Thank you very much!") is None  # punctuation kept: falls to the LLM
    assert s.lookup("Thank you very much. Bye.") is None  # no prefix or partial match
    assert s.lookup("") is None
