"""Collapsible debug drawer: real metrics only, missing values show 'N/A' (never 0). Updates coalesced to <= 4 Hz."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from mac_live_translator.gui.engine_status import engine_line
from mac_live_translator.gui.state.metrics import TIERS, fmt_seconds

INTERVAL_MS = 250  # 4 Hz
SCOPE = "Độ trễ đo đến lúc UI áp dụng nội dung (applied in UI), không phải lúc vẽ lên màn hình."
SERIES_LABELS = (("first_vi_applied", "VI đầu tiên (applied in UI)"), ("final", "VI cuối (final)"),
                 ("first_en", "EN đầu tiên"), ("first_vi_received", "VI đầu tiên nhận được"))
BUFFER_KEYS = ("dropped_drafts", "coalesced", "overflow_critical")


def format_metrics(m: dict[str, Any]) -> str:
    """Plain text for the drawer from a UiState.metrics_snapshot() dict."""
    na = lambda v: "N/A" if v is None else str(v)  # noqa: E731
    lines = [SCOPE, engine_line(), f"Hàng đợi: {na(m.get('backlog'))} · Số segment: {na(m.get('segments'))}"]
    for key, label in SERIES_LABELS:
        s = m.get(key) or {}
        lines.append(f"{label}: P50 {fmt_seconds(s.get('p50'))} · P95 {fmt_seconds(s.get('p95'))} · n={s.get('n', 0)}")
    counts = m.get("counts") or {}
    lines.append("Tier/đếm: " + (", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "N/A"))
    t = m.get("tiers") or {}
    rate = t.get("hit_rate")
    lines.append("Nguồn dịch: " + (" · ".join(f"{k}={t[k]}" for k in TIERS) if t.get("total") else "N/A")
                 + f" · LLM calls={na(t.get('llm_calls') if t.get('total') else None)}"
                 + f" · hit rate={'N/A' if rate is None else f'{rate:.0%}'}")
    buf = {**m, **(m.get("buffer") or {})}  # EventBuffer counters may sit at top level or under "buffer"
    lines.append("Buffer: " + " · ".join(f"{k}={na(buf.get(k))}" for k in BUFFER_KEYS))
    return "\n".join(lines)


class DebugDrawer(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.toggle = QPushButton("Debug ▸")
        self.toggle.setCheckable(True)
        self.body = QLabel("N/A")
        self.body.setWordWrap(True)
        self.body.setVisible(False)  # collapsed by default
        lay = QVBoxLayout(self)
        lay.addWidget(self.toggle)
        lay.addWidget(self.body)
        self.toggle.toggled.connect(self._toggled)
        self._latest: dict[str, Any] | None = None
        self._dirty = False
        self._timer = QTimer(self)
        self._timer.setInterval(INTERVAL_MS)
        self._timer.timeout.connect(self._flush)
        self._timer.start()

    def update_from(self, metrics_snapshot: dict[str, Any]) -> None:
        """Store the newest snapshot; the text is rendered at most once per interval."""
        self._latest, self._dirty = metrics_snapshot, True

    def _flush(self) -> None:
        if self._dirty and self._latest is not None and self.toggle.isChecked():
            self.body.setText(format_metrics(self._latest))
            self._dirty = False

    def _toggled(self, on: bool) -> None:
        self.toggle.setText("Debug ▾" if on else "Debug ▸")
        self.body.setVisible(on)
