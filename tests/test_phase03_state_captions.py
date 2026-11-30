"""Caption pairing, stale handling, cancel, stop, incomplete. Pure Python, no Qt."""

from mac_live_translator.gui.state import UiState


def mk() -> UiState:
    ui = UiState(clock=lambda: 100.0)
    ui.start_session(1)
    return ui


def ev(ui, kind, **d):
    d.setdefault("session", 1)
    return ui.apply_event(kind, d)


def test_vi_pairs_with_own_segment_not_newer_en():
    ui = mk()
    ev(ui, "english_final", id=1, text="Hello there", latency=0.5)
    ev(ui, "english_partial", id=2, text="How are", latency=0.1)
    ev(ui, "vietnamese_partial", id=1, text="Xin chào", status="stable", revision=1)
    v = ui.snapshot().caption
    assert (v.pair_id, v.pair_en, v.pair_vi) == (1, "Hello there", "Xin chào")
    assert (v.pending_en_id, v.pending_en) == (2, "How are")  # separate, never the source of the VI


def test_stale_revision_and_draft_downgrade_discarded():
    ui = mk()
    ev(ui, "english_partial", id=1, text="a b", latency=0.1)
    ev(ui, "vietnamese_partial", id=1, text="mới", status="stable", revision=3)
    assert ev(ui, "vietnamese_partial", id=1, text="cũ", status="stable", revision=2).discarded
    assert ev(ui, "vietnamese_partial", id=1, text="nháp", status="draft", revision=3).discarded
    assert ui.snapshot().caption.pair_vi == "mới"


def test_old_final_goes_to_history_only():
    ui = mk()
    for i in (1, 2):
        ev(ui, "english_final", id=i, text=f"en{i}", latency=0.1)
    ev(ui, "vietnamese_final", id=2, text="vi2", revision=1, latency=1.0, tier="llm")
    ch = ev(ui, "vietnamese_final", id=1, text="vi1", revision=1, latency=1.0, tier="llm")
    assert not ch.caption and ui.snapshot().caption.pair_vi == "vi2"
    assert [r.seg_id for _, r in ui.history_view()] == [1, 2]  # out-of-order final inserted in place


def test_cancel_clears_only_matching_provisional_and_keeps_final():
    ui = mk()
    ev(ui, "english_final", id=1, text="en1", latency=0.1)
    ev(ui, "vietnamese_final", id=1, text="vi1", revision=1, latency=1.0)
    ev(ui, "english_partial", id=2, text="en2", latency=0.1)
    ev(ui, "vietnamese_partial", id=2, text="nháp 2", status="draft", revision=1)
    assert ui.snapshot().caption.pair_id == 2
    ev(ui, "vietnamese_cancelled", id=2)
    v = ui.snapshot().caption
    assert v.pair_id == 1 and v.pair_vi == "vi1" and v.pending_en_id == 2
    assert ev(ui, "vietnamese_partial", id=2, text="muộn", status="stable", revision=1).discarded  # cancelled run
    ev(ui, "vietnamese_cancelled", id=1)  # final is never cleared
    assert ui.snapshot().caption.pair_vi == "vi1"


def test_empty_revision_preview_clears_invalidated_caption():
    ui = mk()
    ev(ui, "english_partial", id=1, text="a", latency=0.1)
    ev(ui, "vietnamese_partial", id=1, text="xin", status="stable", revision=1)
    ev(ui, "translation_revision", id=1, revision=2, preview="")
    assert ui.snapshot().caption.pair_vi == ""


def test_error_survives_stopped_and_stop_keeps_history():
    ui = mk()
    ev(ui, "english_final", id=1, text="en", latency=0.1)
    ev(ui, "vietnamese_final", id=1, text="vi", revision=1, latency=1.0)
    ev(ui, "error", text="Ollama down", fatal=True)
    ev(ui, "stopped")
    snap = ui.snapshot()
    assert snap.status == "error" and snap.error == "Ollama down" and snap.history_len == 1
    ui.start_session(2)
    assert ui.snapshot().history_len == 0 and ui.snapshot().error is None


def test_old_session_event_discarded():
    ui = mk()
    assert ui.apply_event("english_final", {"id": 1, "text": "x", "latency": 0.1, "session": 0}).discarded


def test_incomplete_is_not_final_nor_confirmed():
    ui = mk()
    ev(ui, "english_final", id=1, text="a b c", latency=0.1)
    ev(ui, "translation_incomplete", id=1, revision=1, covered=2, total=3, text="một hai")
    assert ui.snapshot().caption.vi_status == "incomplete"
    rows = ui.history_view(include_incomplete=True)
    assert [r.state for _, r in rows] == ["incomplete"]
    assert ui.history_view(include_incomplete=False) == []
    assert "Dịch chưa đủ ý" in ui.snapshot().banner
    assert ev(ui, "vietnamese_final", id=1, text="x", revision=2, latency=1.0).discarded


def test_freeze_holds_visible_caption_only():
    ui = mk()
    ev(ui, "english_final", id=1, text="en1", latency=0.1)
    ev(ui, "vietnamese_final", id=1, text="vi1", revision=1, latency=1.0)
    ui.freeze()
    ch = ev(ui, "english_final", id=2, text="en2", latency=0.1)
    ev(ui, "vietnamese_final", id=2, text="vi2", revision=1, latency=1.0)
    assert not ch.caption and ui.snapshot().frozen and ui.snapshot().caption.pair_vi == "vi1"
    assert ui.snapshot().history_len == 2  # processing continues
    assert ui.resume().caption and ui.snapshot().caption.pair_vi == "vi2"


def test_flagged_final_with_incomplete_is_never_confirmed():
    ui = mk()
    ev(ui, "english_final", id=1, text="a b c", latency=0.1)
    ev(ui, "vietnamese_final", id=1, text="một", revision=1, latency=1.0, incomplete=True)
    assert ui.snapshot().caption.vi_status == "incomplete"
    assert [r.state for _, r in ui.history_view()] == ["incomplete"]
