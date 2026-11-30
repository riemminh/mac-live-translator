"""EventBuffer: bounded, coalescing, terminal events never dropped."""

from mac_live_translator.gui.event_drain import EventBuffer


def test_drafts_coalesce_per_id_and_keep_newest():
    # proves: 100 partials of one segment collapse to the newest one, other ids stay
    b = EventBuffer()
    for i in range(100):
        b.put("vietnamese_partial", {"id": 1, "text": str(i), "session": 1})
    b.put("vietnamese_partial", {"id": 2, "text": "x", "session": 1})
    out = b.drain()
    assert [(d["id"], d["text"]) for _, d in out] == [(1, "99"), (2, "x")]


def test_final_error_status_stopped_never_dropped_under_draft_flood():
    # proves: with the draft cap exceeded many times, every reliable event is still delivered, in order
    b = EventBuffer(max_drafts=8)
    b.put("status", {"text": "Listening"})
    for i in range(500):
        b.put("english_partial", {"id": i, "text": "x", "session": 1})
        if i % 100 == 0:
            b.put("vietnamese_final", {"id": i, "text": "f", "session": 1})
    b.put("error", {"text": "e", "session": 1})
    b.put("stopped", {"session": 1})
    out = [k for k, _ in b.drain(limit=10_000)]
    assert out[0] == "status" and out[-2:] == ["error", "stopped"]
    assert out.count("vietnamese_final") == 5
    assert out.count("english_partial") <= 8
    assert len(b) == 0
