"""MiniWindow: floating flags, focus safety, pin, opacity minimum, EN toggle."""

from PySide6.QtCore import Qt

from mac_live_translator.gui.mini_window import MIN_OPACITY, MiniWindow
from mac_live_translator.gui.state.captions import CaptionView
from tests.test_phase03_window_support import qapp  # noqa: F401


def test_mini_is_frameless_tool_window_that_does_not_activate(qapp):
    # proves: Tool + frameless, ShowWithoutActivating, no keyboard focus; updating captions never activates it
    m = MiniWindow()
    f = m.windowFlags()
    assert f & Qt.WindowType.Tool and f & Qt.WindowType.FramelessWindowHint
    assert m.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert m.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert (m.width(), m.height()) == (420, 130)
    m.show()
    m.set_caption(CaptionView(1, "Hi", "Chào", "final", "", None, ""))
    assert m.caption.vi.text() == "Chào"
    assert not m.isActiveWindow()
    assert not m.pin_btn.hasFocus() and not m.back_btn.hasFocus()


def test_pin_toggle_sets_flag_and_keeps_window_visible(qapp):
    # proves: Pin toggles WindowStaysOnTopHint (off by default, never forced) and re-shows the window
    m = MiniWindow()
    m.show()
    assert not m.pinned
    m.pin_btn.click()
    assert m.pinned and m.isVisible()
    m.set_pinned(False)
    assert not m.pinned and not m.pin_btn.isChecked()


def test_opacity_has_readable_minimum(qapp):
    # proves: opacity below the minimum is clamped; 1.0 is accepted
    m = MiniWindow()
    m.set_opacity(0.05)
    assert abs(m.windowOpacity() - MIN_OPACITY) < 0.01
    m.set_opacity(1.0)
    assert m.windowOpacity() > 0.99


def test_mini_en_toggle_and_back_signal(qapp):
    # proves: optional EN hides the English line; the back button emits back_requested
    m = MiniWindow()
    m.show()
    m.set_caption(CaptionView(1, "Hi", "Chào", "final", "", None, ""))
    assert m.caption.en.isVisibleTo(m)
    m.set_show_en(False)
    assert not m.caption.en.isVisibleTo(m)
    hits = []
    m.back_requested.connect(lambda: hits.append(1))
    m.back_btn.click()
    assert hits == [1]
