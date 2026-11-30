"""Reset of the live subtitle labels when a new session starts."""

from __future__ import annotations

from typing import Any


def reset_live_labels(win: Any) -> None:
    win.subtitle_state.reset()
    win.english_live.setText("Waiting for speech…")
    win.vietnamese_live.setText("Đang lắng nghe cuộc họp…")
    if hasattr(win, "compact_vi_live"):
        win.compact_vi_live.setText("Đang lắng nghe cuộc họp…")
    if hasattr(win, "recent_captions_label"):
        win.recent_captions_label.setText("Chưa có phụ đề hoàn tất gần đây.")
    if hasattr(win, "listening_badge"):
        win.listening_badge.setText("🟢 Đang nghe (Listening)")
