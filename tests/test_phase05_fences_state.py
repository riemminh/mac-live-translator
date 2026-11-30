"""Phase 05 revision fences, consumer side. Each case notes if it failed before the fix (PRE-FIX FAIL) or only locks behaviour."""

import pytest

from mac_live_translator.gui.state import UiState


def ui_with_en(*ids: int) -> UiState:
    ui = UiState(clock=lambda: 1.0)
    ui.start_session(1)
    for i in ids:
        ui.apply_event("english_final", {"id": i, "text": f"en {i}", "session": 1, "latency": 0.1})
    return ui


def ev(ui: UiState, kind: str, i: int, rev=None, text="vi", **extra):
    d = {"id": i, "session": 1, "text": text, "latency": 1.0, **extra}
    if rev is not None:
        d["revision"] = rev
    if kind == "translation_revision":
        d["preview"] = text
    return ui.apply_event(kind, d)


def seg(ui: UiState, i: int):
    return ui.captions.segs[i]


# (events before, cancel revision, expected (text, status) of id 1 after cancel)
CANCEL = [
    ([("vietnamese_partial", 2, "a")], 2, ("", "")),  # cancel R clears provisional R (PRE-FIX FAIL on emitter: no revision sent)
    ([("vietnamese_partial", 2, "a")], 3, ("", "")),  # R above stored clears too
    ([("vietnamese_partial", 3, "a")], 2, ("a", "stable")),  # newer provisional survives an older cancel
    ([("vietnamese_final", 2, "done")], 5, ("done", "final")),  # a final is never cleared
    ([("vietnamese_partial", 2, "a")], None, ("", "")),  # missing revision: defensive, clears what is shown
    ([], 4, ("", "")),  # cancel with nothing shown is harmless
]


@pytest.mark.parametrize("before,cancel_rev,expect", CANCEL)
def test_cancel_clears_only_up_to_its_revision(before, cancel_rev, expect):
    ui = ui_with_en(1)
    for kind, rev, text in before:
        ev(ui, kind, 1, rev, text, status="stable")
    ev(ui, "vietnamese_cancelled", 1, cancel_rev)
    assert (seg(ui, 1).vi, seg(ui, 1).vi_status) == expect


def test_late_partial_of_cancelled_revision_is_dropped_even_if_cancel_came_first():
    ui = ui_with_en(1)
    ev(ui, "vietnamese_cancelled", 1, 2)  # cancel arrives before the partial it cancels
    assert ev(ui, "vietnamese_partial", 1, 2, "late", status="stable").discarded
    assert ev(ui, "vietnamese_partial", 1, 1, "late", status="stable").discarded
    assert not ev(ui, "vietnamese_partial", 1, 3, "fresh", status="stable").discarded
    assert seg(ui, 1).vi == "fresh"


def test_cancel_of_id_n_does_not_touch_id_n_plus_1():
    ui = ui_with_en(1, 2)
    ev(ui, "vietnamese_partial", 1, 1, "one", status="stable")
    ev(ui, "vietnamese_partial", 2, 1, "two", status="stable")
    ev(ui, "vietnamese_cancelled", 1, 1)
    assert seg(ui, 2).vi == "two" and seg(ui, 1).vi == ""
    assert not ev(ui, "vietnamese_partial", 2, 1, "two+", status="stable").discarded  # id 2 min_revision untouched


FINALS = [  # (stored final revision, new final revision, replaced?)
    (3, 3, False),  # equal revision: first final wins
    (3, 2, False),  # older than stored final
    (3, 4, True),  # strictly newer replaces: allowed (a re-translation after correction)
    (3, None, False),  # no revision never replaces a final
    (None, 1, True),  # stored final had no revision: a numbered final may replace it
    (None, None, False),
]


@pytest.mark.parametrize("stored,new,replaced", FINALS)
def test_final_replacement_rule(stored, new, replaced):
    ui = ui_with_en(1)
    ev(ui, "vietnamese_final", 1, stored, "first")
    ev(ui, "vietnamese_final", 1, new, "second")
    assert seg(ui, 1).vi == ("second" if replaced else "first")


def test_equal_revision_partial_after_final_is_dropped():
    ui = ui_with_en(1)
    ev(ui, "vietnamese_final", 1, 3, "final")
    assert ev(ui, "vietnamese_partial", 1, 3, "p", status="stable").discarded
    assert ev(ui, "vietnamese_partial", 1, 4, "p", status="stable").discarded
    assert seg(ui, 1).vi == "final"


def test_mixed_none_and_int_revisions():
    ui = ui_with_en(1)
    ev(ui, "vietnamese_partial", 1, 3, "r3", status="stable")
    assert ev(ui, "vietnamese_partial", 1, None, "none", status="stable").discarded  # None counts as 0, never beats 3
    assert ev(ui, "translation_revision", 1, 2, "x").discarded
    ev(ui, "vietnamese_final", 1, None, "final")  # a final without revision still lands on a provisional
    assert seg(ui, 1).vi_status == "final"


def test_new_session_resets_revisions_and_drops_old_events():
    ui = ui_with_en(1)
    ev(ui, "vietnamese_partial", 1, 9, "old", status="stable")
    ui.start_session(2)
    assert ui.apply_event("vietnamese_partial", {"id": 1, "session": 1, "revision": 10, "text": "x"}).discarded
    ui.apply_event("english_final", {"id": 1, "text": "e", "session": 2, "latency": 0.1})
    ui.apply_event("vietnamese_partial", {"id": 1, "session": 2, "revision": 0, "text": "new", "status": "stable"})
    assert seg(ui, 1).vi == "new"  # revision 0 accepted: counters restart with the session


def test_events_during_freeze_stay_fenced_and_resume_shows_newest():
    ui = ui_with_en(1)
    ev(ui, "vietnamese_partial", 1, 2, "kept", status="stable")
    ui.freeze()
    held = ui.snapshot().caption
    assert ev(ui, "vietnamese_partial", 1, 1, "stale", status="stable").discarded
    ev(ui, "vietnamese_partial", 1, 3, "newer", status="stable")
    assert ui.snapshot().caption == held
    ui.resume()
    assert ui.snapshot().caption.pair_vi == "newer"
