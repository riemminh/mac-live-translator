"""Dark neutral theme for the Focus UI. High contrast; state is also shown as text, never colour alone."""

from __future__ import annotations

VI_COLOR = "#f8fafc"
EN_COLOR = "#a8b3c4"
ERROR_COLOR = "#fca5a5"
PHASE_COLORS = {
    "idle": "#94a3b8", "loading": "#fbbf24", "listening": "#4ade80",
    "stopping": "#fbbf24", "stopped": "#94a3b8", "error": "#f87171",
}

DARK_THEME_QSS = """
QMainWindow, QWidget#rootWidget, QWidget#miniRoot { background-color: #15171c; color: #e5e7eb; }
QWidget { font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; }
QLabel { color: #e5e7eb; font-size: 13px; }
QLabel#title { font-size: 14px; font-weight: 700; color: #ffffff; }
QLabel#sectionLabel { font-size: 11px; font-weight: 600; color: #94a3b8; }
QLabel#prevLine { font-size: 14px; color: #cbd5e1; }
QLabel#stateLabel { font-size: 12px; color: #cbd5e1; }
QLabel#alert { background-color: #3b1219; border: 1px solid #991b1b; border-radius: 6px;
               color: #fca5a5; font-size: 12px; font-weight: 600; padding: 4px 8px; }
QFrame#sep { background-color: #2a2e37; max-height: 1px; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QPushButton { background-color: #252932; border: 1px solid #3a404c; border-radius: 6px; color: #e5e7eb;
              font-size: 12px; padding: 4px 10px; min-height: 22px; }
QPushButton:hover { background-color: #2f3440; }
QPushButton:checked { background-color: #1e3a5f; border-color: #3b82f6; }
QPushButton:disabled { color: #5b6270; background-color: #1b1e24; border-color: #272b33; }
QPushButton#startBtn { background-color: #14532d; border-color: #22c55e; color: #dcfce7; font-weight: 700; }
QPushButton#stopBtn { background-color: #7f1d1d; border-color: #ef4444; color: #fee2e2; font-weight: 700; }
QPushButton:focus { border-color: #60a5fa; }
QLineEdit, QComboBox, QSpinBox, QListWidget { background-color: #1b1e24; border: 1px solid #3a404c;
              border-radius: 6px; color: #f1f5f9; padding: 3px 6px; }
QCheckBox { color: #e5e7eb; spacing: 6px; }
QScrollBar:vertical { border: none; background: #15171c; width: 8px; }
QScrollBar::handle:vertical { background: #3a404c; min-height: 20px; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


def caption_style(px: int, color: str, bold: bool) -> str:
    """Style for one caption label at an explicit pixel size."""
    return f"font-size: {px}px; color: {color}; font-weight: {'700' if bold else '400'};"
