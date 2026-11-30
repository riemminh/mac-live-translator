"""HistoryView widget (offscreen Qt): incremental updates, search, copy, scrolling. Real UiState, no mocks."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from mac_live_translator.gui.history_view import INCOMPLETE_MARK, HistoryView
from mac_live_translator.gui.state import UiState


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def final(ui, view, i, en=None, vi=None, **kw):
    ui.apply_event("english_final", {"id": i, "text": en or f"Hello {i}", "latency": 0.1, "session": 1})
    ch = ui.apply_event("vietnamese_final", {"id": i, "text": vi or f"Xin chào {i}", "revision": 1,
                                             "latency": 1.0, "session": 1, **kw})
    view.apply_change(ch.history)


def make(max_history=2000):
    ui = UiState(max_history=max_history)
    ui.start_session(1)
    view = HistoryView()
    view.resize(400, 200)
    view.bind(ui)
    view.show()
    return ui, view


def texts(view):
    return [view.list.itemWidget(view.list.item(i)).text.text() for i in range(view.list.count())]


def test_append_and_update_are_incremental_no_model_reset(app):
    """Proves: new rows add one item; earlier row widgets keep identity; the model never resets."""
    ui, view = make()
    resets = []
    view.list.model().modelReset.connect(lambda: resets.append(1))
    inserted = []
    view.list.model().rowsInserted.connect(lambda *_: inserted.append(1))
    final(ui, view, 1)
    first = view.list.itemWidget(view.list.item(0))
    final(ui, view, 2)
    final(ui, view, 3)
    assert view.list.count() == 3 and len(inserted) == 3 and not resets
    assert view.list.itemWidget(view.list.item(0)) is first
    ui.apply_event("translation_incomplete", {"id": 3, "revision": 1, "covered": 1, "total": 3, "text": "x", "session": 1})
    assert view.list.count() == 3


def test_late_old_final_lands_in_place_and_front_trim(app):
    """Proves: out-of-order insert goes to its sorted slot; bound removes oldest and shows the note."""
    ui, view = make(max_history=3)
    for i in (1, 3, 4):
        final(ui, view, i)
    final(ui, view, 2)  # inserted at index 1, then oldest (1) removed
    assert [t.split("\n")[-1] for t in texts(view)] == ["Xin chào 2", "Xin chào 3", "Xin chào 4"]
    assert not view.note.isHidden()


def test_search_filters_and_clearing_restores(app):
    """Proves: search and mode go through ui_state.history_view; incremental inserts respect the filter."""
    ui, view = make()
    final(ui, view, 1, "Good morning", "Chào buổi sáng")
    final(ui, view, 2, "Budget plan", "Kế hoạch ngân sách")
    view.search.setText("ngan sach")  # accent-insensitive
    assert view.list.count() == 1
    final(ui, view, 3, "Another budget", "Ngân sách khác")  # matches: added incrementally
    final(ui, view, 4, "Unrelated", "Không liên quan")  # filtered out
    assert view.list.count() == 2
    view.mode_box.setCurrentText("EN")
    assert view.list.count() == 0 and "Budget" not in "".join(texts(view))
    view.search.setText("")
    assert view.list.count() == 4


def test_copy_row_and_copy_all_use_mode(app):
    """Proves: clipboard text comes from the model rows in the selected mode."""
    ui, view = make()
    final(ui, view, 1, "One", "Một")
    final(ui, view, 2, "Two", "Hai")
    view.copy_all()
    assert QApplication.clipboard().text() == "One\nMột\n\nTwo\nHai"
    view.mode_box.setCurrentText("VI")
    view.list.itemWidget(view.list.item(1)).copy_btn.click()
    assert QApplication.clipboard().text() == "Hai"


def test_follow_bottom_vs_scrolled_away_counter(app):
    """Proves: at bottom new rows are followed; scrolled away they only raise the 'N new below' button."""
    ui, view = make()
    for i in range(1, 15):
        final(ui, view, i)
    app.processEvents()
    bar = view.list.verticalScrollBar()
    assert bar.value() == bar.maximum() and view.jump_btn.isHidden()
    bar.setValue(0)
    assert not ui.history.follow_bottom
    final(ui, view, 15)
    final(ui, view, 16)
    assert bar.value() == 0 and ui.history.new_below == 2
    assert not view.jump_btn.isHidden() and view.jump_btn.text().startswith("2 ")
    view.jump_btn.click()
    assert ui.history.new_below == 0 and view.jump_btn.isHidden() and ui.history.follow_bottom


def test_incomplete_has_text_marker_and_drafts_absent(app):
    """Proves: incomplete rows carry a text marker; draft/pending VI never enters the list."""
    ui, view = make()
    ui.apply_event("english_final", {"id": 1, "text": "Hi", "latency": 0.1, "session": 1})
    view.apply_change(ui.apply_event("vietnamese_partial", {"id": 1, "text": "nháp", "status": "draft",
                                                            "revision": 1, "session": 1}).history)
    assert view.list.count() == 0
    final(ui, view, 2, incomplete=True)
    assert view.list.count() == 1 and texts(view)[0].startswith(INCOMPLETE_MARK)


def test_row_shows_real_hhmm_timestamp_and_none_shows_none(app):
    """INT: HistoryRow.ts is set from the wall clock at apply time and shown as HH:MM; unknown time shows nothing."""
    import time
    from mac_live_translator.gui.history_view import RowWidget
    from mac_live_translator.gui.state.history import HistoryModel, HistoryRow

    m = HistoryModel(wall=lambda: 1_700_000_000.0)
    m.upsert(1, "Hello", "Xin chào", "confirmed")
    assert m.rows[0].ts == 1_700_000_000.0
    m.upsert(1, "Hello", "Xin chào!", "confirmed")
    assert m.rows[0].ts == 1_700_000_000.0  # update keeps first-apply time
    expect = time.strftime("%H:%M", time.localtime(1_700_000_000.0))
    assert RowWidget(m.rows[0], "Both", lambda r: None).text.text().startswith(expect)
    assert not RowWidget(HistoryRow(2, "a", "b"), "Both", lambda r: None).text.text().startswith(expect)
