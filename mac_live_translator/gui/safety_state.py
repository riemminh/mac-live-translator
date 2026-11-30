"""Visible state for pipeline errors and degradation (error, skipped, delayed, health events)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

TELEMETRY = {"status", "vietnamese_partial", "english_partial", "trace", "engine_inference", "coverage", "coverage_final"}
SAFETY_EVENTS = {"error", "translation_skipped", "translation_delayed", "translation_incomplete", "health", "buffer_overflow"}


@dataclass
class SafetyState:
    """Counters and the last error of one session. An error is never cleared by 'stopped'."""

    error: str | None = None
    skipped: int = 0
    delayed: int = 0
    incomplete: int = 0
    dropped_audio: int = 0
    dropped_translation: int = 0
    backlog: int = 0
    last_reason: str = ""
    overflow: int = 0

    def apply(self, kind: str, data: dict[str, Any]) -> None:
        if kind == "error":
            if data.get("fatal", True) or self.error is None:
                self.error = str(data.get("text", "Unknown error"))
        elif kind == "translation_skipped":
            self.skipped += 1
            self.last_reason = str(data.get("reason", ""))
        elif kind == "translation_delayed":
            self.delayed += 1
        elif kind == "translation_incomplete":
            self.incomplete += 1
        elif kind == "buffer_overflow":
            self.overflow += 1
        elif kind == "health":
            dropped = data.get("dropped", {})
            self.dropped_audio = int(dropped.get("audio", 0))
            self.dropped_translation = int(dropped.get("translation", 0))
            self.backlog = int(data.get("translation_backlog", 0))

    def banner(self) -> str:
        """Text for the alert label; empty when nothing is wrong."""
        parts: list[str] = []
        if self.error:
            parts.append(f"⛔ Lỗi: {self.error}")
        if self.skipped:
            parts.append(f"⚠ Bỏ qua {self.skipped} câu ({self.last_reason})")
        if self.dropped_audio:
            parts.append(f"⚠ Rớt audio: {self.dropped_audio}")
        if self.incomplete:
            parts.append(f"⚠ Dịch chưa đủ ý: {self.incomplete} câu")
        if self.delayed:
            parts.append(f"⏳ Dịch chậm: {self.delayed}")
        if self.overflow:
            parts.append("⚠ Hàng đợi sự kiện UI đầy: không mất sự kiện quan trọng nhưng UI bị trễ")
        if self.backlog >= 4:
            parts.append(f"⏳ Hàng đợi: {self.backlog}")
        return "  |  ".join(parts)


def handle_safety_event(win: Any, kind: str, data: dict[str, Any]) -> None:
    """Update the session's SafetyState and show it in the always-visible alert label."""
    win.safety.apply(kind, data)
    text = win.safety.banner()
    win.alert_label.setText(text)
    win.alert_label.setVisible(bool(text))
    if kind == "error":
        win.status.setText(f"Error: {win.safety.error}")
