"""Settings view: a back button above the SettingsPanel."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from mac_live_translator.gui.settings_panel import SettingsPanel


class SettingsPage(QWidget):
    def __init__(self, panel: SettingsPanel) -> None:
        super().__init__()
        self.back_btn = QPushButton("← Quay lại")
        row = QHBoxLayout()
        row.addWidget(self.back_btn)
        row.addStretch(1)
        self.memory_btn = QPushButton("Quản lý bộ nhớ…")
        row.addWidget(self.memory_btn)
        lay = QVBoxLayout(self)
        lay.addLayout(row)
        scroll = QScrollArea()  # small windows scroll instead of growing the minimum size
        scroll.setWidgetResizable(True)
        scroll.setWidget(panel)
        lay.addWidget(scroll, 1)
