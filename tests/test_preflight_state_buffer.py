"""EventBuffer: ordering, bounds, critical events never lost, counters, threads."""

import threading

from mac_live_translator.gui.event_drain import EventBuffer
from mac_live_translator.gui.state import UiState


def kinds(b: EventBuffer) -> list[tuple[str, object]]:
    return [(k, d.get("text", d.get("id"))) for k, d in b.drain(10_000)]


def test_draft_after_final_stays_after_it_and_old_draft_before():
    b = EventBuffer()
    b.put("vietnamese_partial", {"id": 1, "text": "d1", "session": 1})
    b.put("vietnamese_final", {"id": 1, "text": "F", "session": 1})
    b.put("vietnamese_partial", {"id": 1, "text": "d2", "session": 1})
    assert kinds(b) == [("vietnamese_final", "F"), ("vietnamese_partial", "d2")]  # coalesced draft moved after F
    assert b.counters()["coalesced"] == 1


def test_draft_after_cancel_never_applied_before_it_and_does_not_resurrect():
    b = EventBuffer()
    b.put("vietnamese_partial", {"id": 1, "text": "d1", "revision": 1, "session": 1})
    b.put("vietnamese_cancelled", {"id": 1, "revision": 1, "session": 1})
    b.put("vietnamese_partial", {"id": 1, "text": "late", "revision": 1, "session": 1})
    ui = UiState(clock=lambda: 1.0)
    ui.start_session(1)
    ui.apply_event("english_final", {"id": 1, "text": "a", "session": 1, "latency": 0.1})
    order = [k for k, _ in b.drain()]
    assert order == ["vietnamese_cancelled", "vietnamese_partial"]
    ui.apply_event("vietnamese_partial", {"id": 1, "text": "d1", "revision": 1, "session": 1})
    ui.apply_event("vietnamese_cancelled", {"id": 1, "revision": 1, "session": 1})
    assert ui.apply_event("vietnamese_partial", {"id": 1, "text": "late", "revision": 1, "session": 1}).discarded
    assert ui.snapshot().caption.pair_vi == ""


def test_interleaved_order_of_critical_events_is_arrival_order():
    b = EventBuffer(max_drafts=4)
    seq = []
    for i in range(50):
        b.put("english_partial", {"id": i, "text": "p", "session": 1})
        if i % 5 == 0:
            b.put("vietnamese_final", {"id": i, "text": f"f{i}", "session": 1})
            seq.append(f"f{i}")
    assert [t for k, t in kinds(b) if k == "vietnamese_final"] == seq


def test_bound_with_only_drafts_drops_oldest_and_counts():
    b = EventBuffer(max_drafts=10)
    for i in range(100):
        b.put("vietnamese_partial", {"id": i, "text": "x", "session": 1})
    c = b.counters()
    assert c["queued"] == 10 and c["dropped_drafts"] == 90 and c["overflow_critical"] == 0
    assert [d["id"] for _, d in b.drain()] == list(range(90, 100))


def test_critical_flood_loses_nothing_and_warns_once_visibly():
    b = EventBuffer(max_drafts=4, max_critical=20)
    for i in range(100):
        b.put("vietnamese_final", {"id": i, "text": "f", "session": 1})
    out = b.drain(10_000)
    assert [d["id"] for k, d in out if k == "vietnamese_final"] == list(range(100))
    assert sum(k == "buffer_overflow" for k, _ in out) == 1
    assert b.counters()["overflow_critical"] == 80 and b.counters()["dropped_drafts"] == 0
    ui = UiState()
    ui.start_session(1)
    warn = next(d for k, d in out if k == "buffer_overflow")
    assert ui.apply_event("buffer_overflow", warn).banner
    assert "đầy" in ui.snapshot().banner


def test_overflow_episode_rearms_after_drain():
    b = EventBuffer(max_critical=4)
    for _ in range(8):
        b.put("status", {"text": "s"})
    b.drain()
    assert not b.counters()["overflowing"]
    for _ in range(8):
        b.put("status", {"text": "s"})
    assert sum(k == "buffer_overflow" for k, _ in b.drain()) == 1


def test_terminal_events_delivered_after_draft_flood_and_health_kept():
    b = EventBuffer(max_drafts=2)
    b.put("health", {"session": 1, "dropped": {"audio": 1}})
    for i in range(20):
        b.put("english_partial", {"id": i, "session": 1, "text": "x"})
    b.put("error", {"text": "e", "session": 1})
    b.put("stopped", {"session": 1})
    out = [k for k, _ in b.drain(10_000)]
    assert "health" in out and out[-2:] == ["error", "stopped"]


def test_thread_smoke_no_critical_lost_and_order_kept():
    b = EventBuffer(max_drafts=16, max_critical=50)
    n = 3000

    def produce() -> None:
        for i in range(n):
            b.put("english_partial", {"id": i % 7, "text": "p", "session": 1})
            b.put("vietnamese_final", {"id": i, "text": "f", "session": 1})

    t = threading.Thread(target=produce)
    t.start()
    got: list[int] = []
    while t.is_alive() or len(b):
        got += [d["id"] for k, d in b.drain(50) if k == "vietnamese_final"]
    t.join()
    assert got == list(range(n))
