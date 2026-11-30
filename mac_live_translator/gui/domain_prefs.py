"""Settings group for the Phase 04 tiers: domain checkboxes plus templates and preloaded switches."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QCheckBox, QWidget, QVBoxLayout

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

    def widgets(self) -> list[QCheckBox]:
        return [*self.domains.values(), self.templates, self.preloaded]

    def values(self) -> dict[str, Any]:
        return {"memory_domains": [d for d, b in self.domains.items() if b.isChecked()],
                "memory_templates": self.templates.isChecked(), "memory_preloaded": self.preloaded.isChecked()}

    def load(self, q: Any) -> None:
        for d, b in self.domains.items():
            b.setChecked(q.value("domain_" + d, True, type=bool))
        self.templates.setChecked(q.value("memory_templates", True, type=bool))
        self.preloaded.setChecked(q.value("memory_preloaded", True, type=bool))

    def save(self, q: Any) -> None:
        for d, b in self.domains.items():
            q.setValue("domain_" + d, b.isChecked())
        q.setValue("memory_templates", self.templates.isChecked())
        q.setValue("memory_preloaded", self.preloaded.isChecked())

    def set_running(self, running: bool) -> None:
        for b in self.widgets():
            b.setEnabled(not running)  # staged: edits made during a run apply at the next Start
