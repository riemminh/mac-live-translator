"""History model and metrics model. Pure Python, no Qt."""

from mac_live_translator.gui.state import UiState
from mac_live_translator.gui.state.history import HistoryModel
from mac_live_translator.gui.state.metrics import fmt_seconds, percentile


def final(ui, i, en="Hello", vi="Xin chào", **kw):
    ui.apply_event("english_final", {"id": i, "text": en, "latency": 0.1, "session": 1})
    return ui.apply_event("vietnamese_final", {"id": i, "text": vi, "revision": 1, "latency": 1.0, "session": 1, **kw})


def test_draft_never_in_history_pending_is_separate_flag():
    ui = UiState()
    ui.start_session(1)
    ui.apply_event("english_final", {"id": 1, "text": "Hi", "latency": 0.1, "session": 1})
    ui.apply_event("vietnamese_partial", {"id": 1, "text": "nháp", "status": "draft", "revision": 1, "session": 1})
    assert ui.history_view() == []
    pend = ui.history_view(include_pending=True)
    assert [(i, r.state) for i, r in pend] == [(None, "pending")]


def test_bounded_incremental_and_oldest_removed():
    h = HistoryModel(max_rows=3)
    for i in range(1, 5):
        ch = h.upsert(i, f"e{i}", f"v{i}", "confirmed")
    assert len(h.rows) == 3 and h.oldest_removed == 1 and ch.inserted == (2,) and ch.removed_front == 1
    assert h.upsert(3, "e3", "v3b", "confirmed").updated == (1,)
    assert h.upsert(3, "x", "y", "incomplete").updated == ()  # confirmed never downgraded


def test_search_modes_copy_and_accent_insensitive():
    ui = UiState()
    ui.start_session(1)
    final(ui, 1, "Could you introduce yourself?", "Bạn có thể giới thiệu bản thân không?")
    final(ui, 2, "Other", "Khác")
    assert [r.seg_id for _, r in ui.history_view("gioi thieu", "VI")] == [1]
    assert ui.history_view("gioi thieu", "EN") == []
    assert [r.seg_id for _, r in ui.history_view("INTRODUCE", "EN")] == [1]
    rows = [r for _, r in ui.history_view("khac")]
    assert HistoryModel.copy_text(rows, "Both") == "Other\nKhác"


def test_new_below_counter_and_follow_bottom():
    ui = UiState()
    ui.start_session(1)
    final(ui, 1)
    ui.history.set_at_bottom(False)
    final(ui, 2)
    final(ui, 3)
    assert ui.snapshot().history_new_below == 2 and not ui.snapshot().history_follow_bottom
    ui.history.jump_to_latest()
    assert ui.snapshot().history_new_below == 0 and ui.snapshot().history_follow_bottom


def test_percentiles_none_when_insufficient_and_na_format():
    assert percentile([1.0, 2.0], 50) is None
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert fmt_seconds(None) == "N/A" and fmt_seconds(0.0) == "0.00s"


def test_first_vi_applied_uses_injected_clock_and_missing_is_none():
    t = [10.0]
    ui = UiState(clock=lambda: t[0])
    ui.start_session(1)
    ui.apply_event("english_partial", {"id": 1, "text": "a", "latency": 0.4, "session": 1})  # onset = 9.6
    t[0] = 11.1
    ui.apply_event("vietnamese_partial", {"id": 1, "text": "x", "status": "stable", "revision": 1, "session": 1})
    t[0] = 12.0
    ui.apply_event("vietnamese_partial", {"id": 1, "text": "xy", "status": "stable", "revision": 2, "session": 1})
    row = ui.metrics.per_seg[1]
    assert abs(row["first_vi_applied"] - 1.5) < 1e-9 and row["final"] is None and row["tier"] is None
    snap = ui.metrics_snapshot()
    assert snap["first_vi_applied"]["n"] == 1 and snap["first_vi_applied"]["p50"] is None  # too few samples


def test_tier_counts_and_discarded_stale_not_measured():
    ui = UiState(clock=lambda: 5.0)
    ui.start_session(1)
    final(ui, 1, tier="session_exact", first_token_received_latency=0.2)
    ui.apply_event("vietnamese_partial", {"id": 1, "text": "late", "status": "stable", "revision": 9, "session": 1})
    snap = ui.metrics_snapshot()
    assert snap["counts"]["tier:session_exact"] == 1
    assert ui.metrics.per_seg[1]["first_vi_received"] == 0.2
    assert ui.metrics.per_seg[1]["tier"] == "session_exact"
