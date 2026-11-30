"""Stale revision fences, table-driven: event kind x (older, equal, newer) x stored (draft, stable, final)."""

import pytest

from mac_live_translator.gui.state import UiState


def mk(stored: str, rev: int = 5) -> UiState:
    ui = UiState(clock=lambda: 1.0)
    ui.start_session(1)
    ui.apply_event("english_final", {"id": 1, "text": "a b", "session": 1, "latency": 0.1})
    kind = "vietnamese_final" if stored == "final" else "vietnamese_partial"
    ui.apply_event(kind, {"id": 1, "text": "gốc", "status": stored, "revision": rev, "session": 1, "latency": 1.0})
    return ui


def vi(ui: UiState) -> str:
    return ui.snapshot().caption.pair_vi


def send(ui: UiState, kind: str, rev: int | None, **extra):
    d = {"id": 1, "session": 1, "text": "mới", "latency": 1.0, **extra}
    if rev is not None:
        d["revision"] = rev
    if kind == "translation_revision":
        d["preview"] = "mới"
    return ui.apply_event(kind, d)


# (kind, extra, stored, rev delta, expected text after). Delta is relative to stored revision 5.
CASES = [
    ("vietnamese_partial", {"status": "stable"}, "draft", -1, "gốc"),  # older partial: pre-fix also discarded
    ("vietnamese_partial", {"status": "stable"}, "stable", -1, "gốc"),
    ("vietnamese_partial", {"status": "stable"}, "final", -1, "gốc"),
    ("vietnamese_partial", {"status": "stable"}, "draft", 0, "mới"),
    ("vietnamese_partial", {"status": "draft"}, "stable", 0, "gốc"),  # draft never beats stable of same revision
    ("vietnamese_partial", {"status": "stable"}, "stable", 1, "mới"),
    ("vietnamese_partial", {"status": "stable"}, "final", 1, "gốc"),
    ("translation_revision", {}, "draft", -1, "gốc"),
    ("translation_revision", {}, "stable", 0, "gốc"),
    ("translation_revision", {}, "stable", 1, "mới"),
    ("translation_revision", {}, "final", 1, "gốc"),
    ("vietnamese_cancelled", {}, "draft", -1, "gốc"),  # pre-fix: cleared a newer caption
    ("vietnamese_cancelled", {}, "stable", -1, "gốc"),  # pre-fix: cleared a newer caption
    ("vietnamese_cancelled", {}, "stable", 0, ""),
    ("vietnamese_cancelled", {}, "draft", 1, ""),
    ("vietnamese_cancelled", {}, "final", 1, "gốc"),
    ("vietnamese_final", {}, "draft", -1, "gốc"),  # pre-fix: older final replaced a newer provisional
    ("vietnamese_final", {}, "stable", 0, "mới"),
    ("vietnamese_final", {}, "stable", 1, "mới"),
    ("vietnamese_final", {}, "final", -1, "gốc"),  # pre-fix: also discarded
    ("vietnamese_final", {}, "final", 0, "gốc"),
    ("vietnamese_final", {}, "final", 1, "mới"),  # newer final replaces an older final (pre-fix: discarded)
]


@pytest.mark.parametrize("kind,extra,stored,delta,expected", CASES)
def test_revision_fence(kind, extra, stored, delta, expected):
    ui = mk(stored)
    send(ui, kind, 5 + delta, **extra)
    assert vi(ui) == expected


def test_cancel_blocks_late_partials_of_cancelled_run_but_not_newer():
    ui = mk("stable", 5)
    send(ui, "vietnamese_cancelled", 5)
    assert vi(ui) == ""
    assert send(ui, "vietnamese_partial", 4, status="stable").discarded
    assert send(ui, "vietnamese_partial", 5, status="stable").discarded
    send(ui, "vietnamese_partial", 6, status="stable")
    assert vi(ui) == "mới"


def test_missing_revision_never_clobbers_newer_data_or_crashes():
    ui = mk("stable", 5)
    assert send(ui, "vietnamese_partial", None, status="stable").discarded  # treated as revision 0
    assert vi(ui) == "gốc"
    send(ui, "vietnamese_final", None)  # no revision: accepted when nothing final is stored
    assert vi(ui) == "mới"
    assert send(ui, "vietnamese_final", None, text="x").discarded  # final stays
    assert vi(ui) == "mới"


def test_cancel_without_revision_clears_shown_provisional_and_fences_it():
    ui = mk("stable", 5)
    send(ui, "vietnamese_cancelled", None)
    assert vi(ui) == ""
    assert send(ui, "vietnamese_partial", 5, status="stable").discarded


def test_malformed_revision_is_ignored():
    ui = mk("stable", 5)
    send(ui, "vietnamese_final", "abc")
    assert vi(ui) == "mới"


def test_english_partial_older_revision_discarded():
    ui = UiState(clock=lambda: 1.0)
    ui.start_session(1)
    ui.apply_event("english_partial", {"id": 1, "text": "new", "revision": 3, "session": 1, "latency": 0.1})
    assert ui.apply_event("english_partial", {"id": 1, "text": "old", "revision": 2, "session": 1, "latency": 0.1}).discarded
    assert ui.snapshot().caption.pending_en == "new"
