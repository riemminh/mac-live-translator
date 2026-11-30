"""Settings group for the Phase 04 tiers: domain checkboxes plus templates and preloaded switches."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QCheckBox, QSpinBox, QWidget, QVBoxLayout

from mac_live_translator.memory.chain import DOMAINS

LABELS = {"daily": "Hội thoại hàng ngày", "interview": "Phỏng vấn tiếng Anh",
          "workplace": "Công sở", "software": "Phát triển phần mềm"}


class DomainPrefs(QWidget):
    """Plain checkboxes; values are UI preferences only. The panel locks them while a run is active."""

    def __init__(self) -> None:
        super().__init__()
        self.domains = {d: QCheckBox(LABELS[d]) for d in DOMAINS}
        self.templates = QCheckBox("Mẫu câu có số/ngày/giờ (template)")
        self.preloaded = QCheckBox("Cụm từ soạn sẵn (preloaded)")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        for box in (*self.domains.values(), self.templates, self.preloaded):
            box.setChecked(True)
            lay.addWidget(box)
        self.session_cap = QSpinBox()
        self.index_cap = QSpinBox()
        for cap, label, default in ((self.session_cap, "RAM phiên: ", 2000),
                                    (self.index_cap, "RAM lưu lâu dài: ", 10_000)):
            cap.setRange(1, 20_000)
            cap.setPrefix(label)
            cap.setSuffix(" mục")
            cap.setValue(default)
            lay.addWidget(cap)

    def signals(self) -> list:
        return [*(box.toggled for box in self.widgets()), self.session_cap.valueChanged, self.index_cap.valueChanged]

    def widgets(self) -> list[QCheckBox]:
        return [*self.domains.values(), self.templates, self.preloaded]

    def values(self) -> dict[str, Any]:
        return {"memory_domains": [d for d, b in self.domains.items() if b.isChecked()],
                "memory_templates": self.templates.isChecked(), "memory_preloaded": self.preloaded.isChecked(),
                "memory_session_cap": self.session_cap.value(), "memory_index_cap": self.index_cap.value()}

    def load(self, q: Any) -> None:
        for d, b in self.domains.items():
            b.setChecked(q.value("domain_" + d, True, type=bool))
        self.templates.setChecked(q.value("memory_templates", True, type=bool))
        self.preloaded.setChecked(q.value("memory_preloaded", True, type=bool))
        self.session_cap.setValue(q.value("memory_session_cap", 2000, type=int))
        self.index_cap.setValue(q.value("memory_index_cap", 10_000, type=int))

    def save(self, q: Any) -> None:
        for d, b in self.domains.items():
            q.setValue("domain_" + d, b.isChecked())
        q.setValue("memory_templates", self.templates.isChecked())
        q.setValue("memory_preloaded", self.preloaded.isChecked())

    def set_running(self, running: bool) -> None:
        for b in (*self.widgets(), self.session_cap, self.index_cap):
            b.setEnabled(not running)  # staged: edits made during a run apply at the next Start
