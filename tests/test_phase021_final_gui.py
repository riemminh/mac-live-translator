"""Old finals reach history without overwriting the active caption."""

from mac_live_translator.gui.state import UiState


def setup() -> UiState:
    ui = UiState()
    ui.start_session(1)
    return ui


def send(ui: UiState, kind: str, **data):
    data.setdefault("session", 1)
    return ui.apply_event(kind, data)


def final(ui: UiState, seg_id: int, text: str) -> None:
    send(ui, "english_final", id=seg_id, text="Final source")
    send(ui, "vietnamese_final", id=seg_id, text=text, latency=0.5, revision=1)


def test_old_final_after_newer_partial_keeps_live_caption():
    ui = setup()
    send(ui, "vietnamese_partial", id=1, text="một", status="stable", revision=1)
    send(ui, "vietnamese_partial", id=2, text="hai đang nói", status="stable", revision=1)
    final(ui, 1, "Câu một cũ")
    view = ui.snapshot().caption
    assert view.pair_id == 2 and view.pair_vi == "hai đang nói"
    assert [row.vi for row in ui.history.rows] == ["Câu một cũ"]


def test_current_segment_final_still_updates_live_caption():
    ui = setup()
    send(ui, "vietnamese_partial", id=2, text="hai", status="stable", revision=1)
    final(ui, 2, "Câu hai xong")
    view = ui.snapshot().caption
    assert view.pair_vi == "Câu hai xong" and view.vi_status == "final"


def test_repeated_final_same_id_is_ignored():
    ui = setup()
    final(ui, 3, "Một lần")
    final(ui, 3, "Lần hai")
    assert len(ui.history.rows) == 1 and ui.snapshot().caption.pair_vi == "Một lần"


def test_late_event_from_old_session_ignored():
    ui = setup()
    send(ui, "vietnamese_final", id=5, text="cũ", latency=0.1, session=0)
    assert not ui.history.rows and not ui.snapshot().caption.pair_vi
