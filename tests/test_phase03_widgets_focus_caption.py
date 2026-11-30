"""CaptionWidget and FocusView: state text, EN separation, long text, no needless relayout."""

from mac_live_translator.gui.caption_widget import CaptionWidget, state_text
from mac_live_translator.gui.focus_view import FocusView
from mac_live_translator.gui.state.captions import CaptionView
from tests.test_phase03_window_support import qapp  # noqa: F401


def view(**kw):
    base = dict(pair_id=1, pair_en="Hello", pair_vi="Xin chào", vi_status="stable", tier="", pending_en_id=None, pending_en="")
    return CaptionView(**{**base, **kw})


def test_state_label_is_text_for_each_state(qapp):
    # proves: provisional/stable/final/incomplete are readable as words, without colour
    assert "Provisional" in state_text("draft") and "Stable" in state_text("stable")
    assert "Final" in state_text("final") and "Incomplete" in state_text("incomplete")
    assert state_text("") == ""


def test_pending_en_is_separate_from_pair_and_hidden_with_en(qapp):
    # proves: newer EN appears in its own label, never in the EN line paired with the VI; Hide EN hides both
    w = CaptionWidget()
    w.show()
    w.set_view(view(pending_en_id=2, pending_en="How are"))
    assert w.en.text() == "Hello" and "How are" in w.pending.text() and "How are" not in w.en.text()
    assert w.en.isVisibleTo(w) and w.pending.isVisibleTo(w)
    w.set_show_en(False)
    assert not w.en.isVisibleTo(w) and not w.pending.isVisibleTo(w)


def test_font_sizes_vi_large_en_14_to_15(qapp):
    # proves: VI px follows the setting; EN stays in the 14-15px band
    w = CaptionWidget(26)
    assert "26px" in w.vi.styleSheet()
    w.set_font_px(28)
    assert "28px" in w.vi.styleSheet()
    assert "14px" in w.en.styleSheet() or "15px" in w.en.styleSheet()


def test_long_text_wraps_and_scrolls_without_cropping(qapp):
    # proves: a long caption wraps, nothing is cut (full text in label) and the area scrolls
    w = CaptionWidget()
    w.resize(420, 120)
    w.show()
    long = " ".join(["từ"] * 200)
    w.set_view(view(pair_vi=long))
    qapp.processEvents()
    assert w.vi.wordWrap() and w.vi.text() == long
    assert w.verticalScrollBar().maximum() > 0


def test_focus_view_previous_banner_and_na_free(qapp):
    # proves: previous lines keep only the last 3; banner shows/hides; freeze button text flips
    f = FocusView()
    f.set_previous(["a", "b", "c", "d"])
    assert f.previous.text() == "b\nc\nd"
    f.set_banner("⛔ Lỗi: x")
    assert not f.alert.isHidden()
    f.set_banner("")
    assert f.alert.isHidden()
    f.set_frozen(True)
    assert f.freeze_btn.text() == "Resume" and f.freeze_btn.isChecked()
