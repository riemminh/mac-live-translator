"""`UiState`: the single object Phase 03 widgets use. Pure Python, no Qt, no threads.

Call `start_session(id)`, then `apply_event(kind, data)` on the GUI thread for each pipeline event.
Read `snapshot()`, `history_view()`, `metrics_snapshot()` to draw. `UiChange` says what to redraw.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from mac_live_translator.gui.safety_state import SAFETY_EVENTS, SafetyState
from mac_live_translator.gui.state.captions import PROVISIONAL, CaptionState, CaptionView
from mac_live_translator.gui.state.history import HistoryChange, HistoryModel, HistoryRow, fold
from mac_live_translator.gui.state.metrics import MetricsModel

CAPTION_EVENTS = {
    "english_partial", "english_final", "vietnamese_partial", "vietnamese_final",
    "vietnamese_cancelled", "translation_revision", "translation_incomplete",
}


@dataclass(frozen=True)
class UiChange:
    """What an event changed. `discarded` means a stale or foreign event was ignored."""

    caption: bool = False
    history: HistoryChange = field(default_factory=HistoryChange)
    banner: bool = False
    status: bool = False
    discarded: bool = False


@dataclass(frozen=True)
class UiSnapshot:
    status: str  # idle | listening | stopped | error
    frozen: bool
    caption: CaptionView  # the held view while frozen
    banner: str
    error: str | None
    history_len: int
    history_new_below: int
    history_follow_bottom: bool
    history_oldest_removed: int


class UiState:
    def __init__(self, clock: Callable[[], float] = time.monotonic, max_history: int = 2000) -> None:
        self._clock = clock
        self.session: int | None = None
        self.running = False
        self.captions = CaptionState()
        self.history = HistoryModel(max_history)
        self.metrics = MetricsModel()
        self.safety = SafetyState()
        self._held: CaptionView | None = None

    def start_session(self, session_id: int) -> None:
        """New Start: clears captions, metrics, errors and history of the previous session."""
        self.session, self.running, self._held = session_id, True, None
        self.captions, self.safety = CaptionState(), SafetyState()
        self.history.clear()
        self.metrics.reset()

    def apply_event(self, kind: str, data: dict[str, Any]) -> UiChange:
        if self.session is not None and data.get("session", self.session) != self.session:
            return UiChange(discarded=True)  # late event of a previous session
        self.metrics.telemetry(kind, data)
        if kind in SAFETY_EVENTS:
            if kind == "translation_incomplete":
                change = self._caption_event(kind, data)
                if not change.discarded:
                    self.safety.apply(kind, data)
                return change
            before = self.safety.banner()
            self.safety.apply(kind, data)
            return UiChange(banner=self.safety.banner() != before, status=kind == "error")
        if kind == "trace":
            if "id" in data and data.get("source_start") is not None:
                self.metrics.note_onset(data["id"], self._clock(), source_start=data["source_start"])
            return UiChange()
        if kind == "coverage":
            self.metrics.record(kind, data.get("id", -1), self._clock(), data)
            return UiChange()
        if kind == "stopped":
            self.running = False
            self.captions.clear_transient()
            return UiChange(caption=self._held is None, status=True)
        if kind in CAPTION_EVENTS:
            return self._caption_event(kind, data)
        return UiChange()

    def _caption_event(self, kind: str, d: dict[str, Any]) -> UiChange:
        now = self._clock()
        seg_id = d["id"]
        if kind in ("english_partial", "english_final"):
            self.metrics.note_onset(seg_id, now, latency=d.get("latency"))
        changed, accepted = self.captions.apply(kind, d)
        if not accepted:
            return UiChange(discarded=True)
        s = self.captions.segs.get(seg_id)
        if s is not None and not s.filler and (kind != "vietnamese_partial" or d.get("text")):
            self.metrics.record(kind, seg_id, now, d)
        banner = kind == "translation_incomplete"
        hist = HistoryChange()
        if s is not None and not s.filler and s.en_final and s.vi_status in ("final", "incomplete"):
            hist = self.history.upsert(seg_id, s.en, s.vi, "confirmed" if s.vi_status == "final" else "incomplete")
        return UiChange(caption=changed and self._held is None, history=hist, banner=banner)

    def freeze(self) -> None:
        """Hold the visible caption/pair. Processing, history and metrics continue."""
        if self._held is None:
            self._held = self.captions.view()

    def resume(self) -> UiChange:
        """Release the hold; the next snapshot shows the newest consistent pair."""
        was = self._held is not None
        self._held = None
        return UiChange(caption=was)

    def snapshot(self) -> UiSnapshot:
        failed = self.safety.error is not None
        status = "error" if failed and not self.running else ("listening" if self.running else
                                                              ("stopped" if self.session is not None else "idle"))
        return UiSnapshot(
            status, self._held is not None, self._held or self.captions.view(), self.safety.banner(),
            self.safety.error, len(self.history.rows), self.history.new_below,
            self.history.follow_bottom, self.history.oldest_removed,
        )

    def history_view(self, query: str = "", mode: str = "Both", include_pending: bool = False,
                     include_incomplete: bool = True) -> list[tuple[int | None, HistoryRow]]:
        """Filtered rows as (model index, row). Pending rows (EN final, no VI yet) are labelled and have index None."""
        rows: list[tuple[int | None, HistoryRow]] = list(self.history.view(query, mode, include_incomplete))
        if include_pending:
            done = {r.seg_id for r in self.history.rows}
            pend = [HistoryRow(s.id, s.en, s.vi, "pending") for s in sorted(self.captions.segs.values(), key=lambda x: x.id)
                    if s.en_final and not s.filler and s.id not in done and s.vi_status not in ("final", "incomplete")]
            q = fold(query.strip())
            rows += [(None, r) for r in pend if not q or q in fold({"EN": r.en, "VI": r.vi}.get(mode, r.en + r.vi))]
        return rows

    def metrics_snapshot(self) -> dict[str, Any]:
        return self.metrics.snapshot()
