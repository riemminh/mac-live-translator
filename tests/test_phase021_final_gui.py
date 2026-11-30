"""Old Vietnamese finals go to history only; the live caption keeps the newest segment. No Qt window."""

from types import SimpleNamespace

from mac_live_translator.gui import translation_events
from mac_live_translator.gui.subtitle_state import SubtitleState
from mac_live_translator.gui.translation_events import handle_translation_event


class Label:
    def __init__(self) -> None:
        self.text = ""

    def setText(self, text: str) -> None:
        self.text = text

    def setStyleSheet(self, _s: str) -> None:
        pass


def make_win() -> SimpleNamespace:
    return SimpleNamespace(
        session_id=1, current_id=None, final_vi_ids=set(), final_en_ids=set(), vi_revisions={},
        first_english={}, first_vietnamese_draft={}, first_vietnamese_rendered={}, results=[],
        final_vi=[], final_bi=[], subtitle_state=SubtitleState(), vietnamese=object(), bilingual=object(),
        vietnamese_live=Label(), recent_captions_label=Label(), vi_status_pill=Label(), final_metric=Label(),
        draft_metric=Label(), first_token_metric=Label(),
    )


def send(win, kind, **data):
    data.setdefault("session", 1)
    handle_translation_event(win, kind, data)


def setup(monkeypatch):
    monkeypatch.setattr(translation_events, "show_history", lambda view, lines: None)
    return make_win()


def final(win, seg_id, text):
    send(win, "vietnamese_final", id=seg_id, text=text, latency=0.5)


def test_old_final_after_newer_partial_keeps_live_caption(monkeypatch):
    win = setup(monkeypatch)
    send(win, "vietnamese_partial", id=1, text="một", status="stable", revision=1)
    send(win, "vietnamese_partial", id=2, text="hai đang nói", status="stable", revision=1)
    final(win, 1, "Câu một cũ")
    assert win.vietnamese_live.text == "hai đang nói"
    assert win.subtitle_state.current_vi_cue == "hai đang nói"
    assert win.current_id == 2
    assert any("Câu một cũ" in line for line in win.final_vi)  # still in history
    assert "Câu một cũ" not in win.recent_captions_label.text
    assert win.final_metric.text == ""


def test_current_segment_final_still_updates_live_caption(monkeypatch):
    win = setup(monkeypatch)
    send(win, "vietnamese_partial", id=2, text="hai", status="stable", revision=1)
    final(win, 2, "Câu hai xong")
    assert win.vietnamese_live.text == "Câu hai xong"
    assert win.subtitle_state.status == "final"


def test_repeated_final_same_id_is_ignored(monkeypatch):
    win = setup(monkeypatch)
    final(win, 3, "Một lần")
    final(win, 3, "Lần hai")
    assert len(win.final_vi) == 1 and win.vietnamese_live.text == "Một lần"


def test_late_event_from_old_session_ignored(monkeypatch):
    win = setup(monkeypatch)
    send(win, "vietnamese_final", id=5, text="cũ", latency=0.1, session=0)
    assert win.final_vi == [] and win.vietnamese_live.text == ""


def test_subtitle_state_guard_against_older_segment():
    state = SubtitleState()
    state.update_vietnamese(4, "đang nói", "stable")
    cue, confirmed = state.update_vietnamese(3, "câu cũ", "final")
    assert cue == "đang nói" and confirmed == []
    assert state.current_segment_id == 4 and list(state.recent_captions) == []
