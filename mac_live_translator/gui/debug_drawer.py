"""Collapsible debug drawer: real metrics only, missing values show 'N/A' (never 0). Updates coalesced to <= 4 Hz."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from mac_live_translator.gui.engine_status import engine_line
from mac_live_translator.gui.state.metrics import fmt_seconds

INTERVAL_MS = 250  # 4 Hz
SCOPE = "Độ trễ đo đến lúc UI áp dụng nội dung (applied in UI), không phải lúc vẽ lên màn hình."
SERIES_LABELS = (("first_vi_applied", "VI đầu tiên (applied in UI)"), ("final", "VI cuối (final)"),
                 ("first_vi_received", "VI đầu tiên nhận được"), ("translation", "Dịch CT2"))
BUFFER_KEYS = ("dropped_drafts", "coalesced", "overflow_critical")


def format_metrics(m: dict[str, Any]) -> str:
    """Plain text for the drawer from a UiState.metrics_snapshot() dict."""
    na = lambda v: "N/A" if v is None else str(v)  # noqa: E731
    lines = [SCOPE, engine_line(), f"Hàng đợi: {na(m.get('backlog'))} · Số segment: {na(m.get('segments'))}"]
    for key, label in SERIES_LABELS:
        s = m.get(key) or {}
        lines.append(f"{label}: P50 {fmt_seconds(s.get('p50'))} · P95 {fmt_seconds(s.get('p95'))} · n={s.get('n') or 'N/A'}")
    source = m.get("source")
    lines.append(f"Nguồn dịch: {'EnViT5' if source == 'llm' else na(source or None)}")
    tiers = [f"{k}={v}" for k, v in sorted((m.get("counts") or {}).items()) if k.startswith("tier:")]
    lines.append("Tier/đếm: " + (", ".join(tiers) or "N/A"))
    stats = m.get("runtime") or {}
    asr, rss = m.get("asr_ms"), m.get("peak_rss_mib")
    asr_series = m.get("asr") or {}
    def ms(value: float | None) -> str:
        return "N/A" if value is None else f"{value:.1f} ms"
    lines.append(f"Whisper: {ms(asr)} · P50 {ms(asr_series.get('p50'))} · P95 {ms(asr_series.get('p95'))}"
                 f" · n={na(asr_series.get('n') or None)}"
                 f" · RSS đỉnh tiến trình: {f'{rss:.1f} MiB' if rss is not None else 'N/A'}")
    calls = stats.get("inference")
    breakdown = " · ".join(f"{k}={stats.get('inference:' + k, 0)}" for k in ("fragment", "speculative", "reconcile"))
    lines.append(f"Lần gọi EnViT5: {na(calls)}" + (f" ({breakdown})" if calls else ""))
    lines.append(f"Yêu cầu hủy: {na(stats.get('request:cancelled', 0) if calls else stats.get('request:cancelled'))}"
                 f" · Kết quả stale: {na(stats.get('request:stale', 0) if calls else stats.get('request:stale'))}")
    lookups = stats.get("lookups")
    def rate(*tiers: str) -> str:
        return f"{sum(stats.get('lookup:' + t, 0) for t in tiers) / lookups:.1%}" if lookups else "N/A"
    lines.append(f"Hit theo {na(lookups)} lượt tra · Exact {rate('session_exact', 'persistent_exact')}"
                 f" · Preloaded {rate('preloaded_exact')} · Template {rate('template')}")
    lines.append(f"Cache từ chối: {na(stats.get('rejected'))} / {na(stats.get('commits'))}")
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
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.body)
        self.scroll.setWidgetResizable(True)
        self.scroll.setMaximumHeight(170)
        self.scroll.hide()
        self.body.hide()
        lay = QVBoxLayout(self)
        lay.addWidget(self.toggle)
        lay.addWidget(self.scroll)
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
        self.scroll.setVisible(on)
        self.body.setVisible(on)
