import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

from mac_live_translator.gui.safety_state import SafetyState
from mac_live_translator.gui.translation_events import handle_translation_event
from mac_live_translator.pipeline.session import SessionEmitter


def test_events_carry_session_and_timestamp():
    sink: list = []
    emit = SessionEmitter(lambda k, d: sink.append((k, d)), 7, clock=lambda: 12.5)
    emit("english_final", {"id": 1})
    assert sink == [("english_final", {"id": 1, "session": 7, "ts": 12.5})]


def test_old_session_threads_cannot_emit_into_new_session():
    sink: list = []
    old, new = SessionEmitter(lambda k, d: sink.append((k, d)), 1), SessionEmitter(lambda k, d: sink.append((k, d)), 2)
    release = threading.Event()

    def late_worker():  # a thread of the stopped session that outlives Stop
        release.wait(2)
        old("vietnamese_final", {"id": 1, "text": "stale"})

    t = threading.Thread(target=late_worker)
    t.start()
    old.close()  # run() returned: session 1 is over
    new("english_partial", {"id": 1, "text": "fresh"})
    release.set()
    t.join()
    assert [(d["session"], d["text"]) for _, d in sink] == [(2, "fresh")]


def make_win(session_id: int = 2) -> MagicMock:
    win = MagicMock()
    win.session_id = session_id
    win.safety = SafetyState()
    win.current_id = None
    return win


def test_ui_ignores_events_of_a_previous_session():
    win = make_win(2)
    handle_translation_event(win, "vietnamese_final", {"id": 1, "text": "stale", "latency": 1.0, "session": 1})
    win.vietnamese_live.setText.assert_not_called()
    assert 1 not in win.final_vi_ids.add.call_args_list


def test_error_is_visible_and_not_overwritten_by_stopped():
    win = make_win()
    handle_translation_event(win, "error", {"text": "Ollama is unavailable", "fatal": True, "session": 2})
    win.alert_label.setVisible.assert_called_with(True)
    assert "Ollama is unavailable" in win.alert_label.setText.call_args[0][0]
    win.status.setText.reset_mock()
    handle_translation_event(win, "stopped", {"session": 2})
    assert win.safety.error == "Ollama is unavailable"
    for call in win.status.setText.call_args_list:
        assert call[0][0] != "Stopped"
    assert "lỗi" in win.vietnamese_live.setText.call_args[0][0].lower()


def test_clean_stop_still_says_stopped():
    win = make_win()
    handle_translation_event(win, "stopped", {"session": 2})
    win.status.setText.assert_called_with("Stopped")


def test_skipped_delayed_and_health_are_shown():
    win = make_win()
    handle_translation_event(win, "translation_skipped", {"id": 3, "reason": "audio overflow", "session": 2})
    handle_translation_event(win, "translation_delayed", {"id": 3, "reason": "slow", "session": 2})
    handle_translation_event(win, "health", {"dropped": {"audio": 5, "translation": 1}, "translation_backlog": 6, "session": 2})
    text = win.alert_label.setText.call_args[0][0]
    assert "audio overflow" in text and "Rớt audio: 5" in text and "Dịch chậm: 1" in text and "Hàng đợi: 6" in text
    assert win.safety.skipped == 1 and win.safety.delayed == 1


def test_non_fatal_error_does_not_replace_first_error():
    state = SafetyState()
    state.apply("error", {"text": "first", "fatal": True})
    state.apply("error", {"text": "second", "fatal": False})
    assert state.error == "first"


def test_late_partial_of_older_segment_does_not_take_over_live_cue():
    win = make_win()
    win.current_id = 5
    win.final_vi_ids = set()
    win.vi_revisions = {}
    handle_translation_event(win, "vietnamese_partial", {"id": 4, "text": "old", "revision": 1, "session": 2})
    win.subtitle_state.update_vietnamese.assert_not_called()
    assert win.current_id == 5
