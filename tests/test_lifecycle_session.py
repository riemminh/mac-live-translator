import threading

from mac_live_translator.gui.safety_state import SafetyState
from mac_live_translator.gui.state import UiState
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


def test_ui_ignores_events_of_a_previous_session():
    ui = UiState()
    ui.start_session(2)
    change = ui.apply_event("vietnamese_final", {"id": 1, "text": "stale", "latency": 1.0, "session": 1})
    assert change.discarded and not ui.snapshot().caption.pair_vi


def test_error_is_visible_and_not_overwritten_by_stopped():
    ui = UiState()
    ui.start_session(2)
    ui.apply_event("error", {"text": "EnViT5 is unavailable", "fatal": True, "session": 2})
    ui.apply_event("stopped", {"session": 2})
    assert ui.snapshot().status == "error" and "EnViT5 is unavailable" in ui.safety.banner()


def test_clean_stop_still_says_stopped():
    ui = UiState()
    ui.start_session(2)
    ui.apply_event("stopped", {"session": 2})
    assert ui.snapshot().status == "stopped"


def test_skipped_delayed_and_health_are_shown():
    ui = UiState()
    ui.start_session(2)
    ui.apply_event("translation_skipped", {"id": 3, "reason": "audio overflow", "session": 2})
    ui.apply_event("translation_delayed", {"id": 3, "reason": "slow", "session": 2})
    ui.apply_event("health", {"dropped": {"audio": 5, "translation": 1}, "translation_backlog": 6, "session": 2})
    text = ui.safety.banner()
    assert "audio overflow" in text and "Rớt audio: 5" in text and "Dịch chậm: 1" in text and "Hàng đợi: 6" in text
    assert ui.safety.skipped == 1 and ui.safety.delayed == 1


def test_non_fatal_error_does_not_replace_first_error():
    state = SafetyState()
    state.apply("error", {"text": "first", "fatal": True})
    state.apply("error", {"text": "second", "fatal": False})
    assert state.error == "first"


def test_late_partial_of_older_segment_does_not_take_over_live_cue():
    ui = UiState()
    ui.start_session(2)
    for i in (5, 4):
        ui.apply_event("vietnamese_partial", {"id": i, "text": str(i), "revision": 1, "session": 2})
    assert ui.snapshot().caption.pair_id == 5
