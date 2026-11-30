"""Settings panel: devices, engine, memory, display. UI preferences only (QSettings); never transcripts."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QLabel, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from mac_live_translator.audio.diagnose import diagnose_routing
from mac_live_translator.gui import engine_status, memory_delete as md
from mac_live_translator.gui.domain_prefs import DomainPrefs
from mac_live_translator.gui.logging_prefs import LoggingPrefs
from mac_live_translator.gui.run_config import PERSISTENT_DB

MIN_OPACITY = 0.35  # below this a Mini window is unreadable
MODES = (("hybrid", "Hybrid (bộ nhớ + engine dịch)"), ("llm_only", "Chỉ engine dịch (baseline)"))
LOCKED_WHILE_RUNNING = ("input", "output", "mode", "session_memory", "persistent_memory")
PERSIST_TEXT = (
    "Chỉ lưu các cặp câu EN→VI đầy đủ mà bạn xác minh và chọn lưu lâu dài. "
    "Không có audio, không gửi lên mạng. Nút xóa gỡ hẳn file (xóa vật lý) sau khi bạn xác nhận."
)
ROUTING_HELP = "Cần BlackHole 2ch làm đầu vào, và macOS output đặt là Multi-Output Device (BlackHole + tai nghe)."


def default_devices() -> list[dict]:
    from mac_live_translator.audio.devices import devices  # lazy: sounddevice only needed at runtime
    return devices()


def default_output() -> str | None:
    from mac_live_translator.audio.devices import default_output_name
    return default_output_name()


class SettingsPanel(QWidget):
    settings_changed = Signal(dict)
    def __init__(self, devices_fn: Callable[[], list[dict]] = default_devices,
                 settings: QSettings | None = None, default_output_fn: Callable[[], str | None] = default_output,
                 db_path: Path | None = PERSISTENT_DB, clear_fn: md.ClearFn | None = md.default_clear_fn(),
                 confirm_fn: md.ConfirmFn = md.ask_yes_no) -> None:
        super().__init__()
        self._devices_fn, self._default_output_fn = devices_fn, default_output_fn
        self._db_path, self._clear_fn, self._confirm_fn = db_path, clear_fn, confirm_fn
        self._devs: list[dict] = []
        self._qs = settings or QSettings("mac-live-translator", "focus-ui")
        self._running, self._loading = False, True
        self.memory_workspace = None
        self._deleting = None
        self.input_box, self.output_box, self.mode_box = QComboBox(), QComboBox(), QComboBox()
        for key, label in MODES:
            self.mode_box.addItem(label, key)
        self.session_memory = QCheckBox("Bộ nhớ phiên (câu đã dịch dùng lại trong phiên)")
        self.session_memory.setChecked(True)
        self.prefs = DomainPrefs()
        self.persistent = QCheckBox("Lưu bộ nhớ lâu dài trên máy (tùy chọn, mặc định tắt)")
        self.persistent.setChecked(False)
        self.persist_note, self.delete_note = QLabel(PERSIST_TEXT), QLabel()
        self.persist_note.setWordWrap(True); self.delete_note.setWordWrap(True)
        self.delete_btn = QPushButton("Xóa dữ liệu đã lưu")
        self.font = QSpinBox()
        self.font.setRange(12, 72)
        self.font.setValue(28)
        self.show_en = QCheckBox("Hiện tiếng Anh")
        self.show_en.setChecked(True)
        self.on_top = QCheckBox("Luôn ở trên cùng")
        self.opacity = QSlider(Qt.Horizontal)
        self.opacity.setRange(int(MIN_OPACITY * 100), 100)
        self.opacity.setValue(100)
        self.debug = QCheckBox("Bảng debug")
        self.logging_prefs = LoggingPrefs()
        self.diag, self.engine_label = QLabel(), QLabel(engine_status.engine_line())
        self.help, self.locked_note = QLabel(ROUTING_HELP), QLabel("Đang chạy: thay đổi thiết bị/engine/bộ nhớ áp dụng từ lần Start sau.")
        for lbl in (self.diag, self.help):
            lbl.setWordWrap(True)
        self.locked_note.setVisible(False)
        form = QFormLayout()
        for label, w in (("Đầu vào", self.input_box), ("Đầu ra", self.output_box), ("Chế độ dịch", self.mode_box),
                         ("", self.session_memory), ("Miền / tầng", self.prefs), ("", self.persistent), ("", self.persist_note),
                         ("", self.delete_btn), ("", self.delete_note), ("Cỡ chữ", self.font), ("", self.show_en), ("", self.on_top),
                         ("Độ mờ Mini", self.opacity), ("", self.debug), ("Session logging", self.logging_prefs)):
            form.addRow(label, w)
        lay = QVBoxLayout(self)
        for w in (self.help, self.engine_label, self.diag, self.locked_note):
            lay.addWidget(w)
        lay.addLayout(form)
        self.refresh_devices()
        self._load_prefs()
        self._loading = False
        for sig in (self.input_box.currentIndexChanged, self.output_box.currentIndexChanged,
                    self.mode_box.currentIndexChanged, self.session_memory.toggled, self.persistent.toggled, *self.prefs.signals(),
                    self.font.valueChanged, self.show_en.toggled, self.on_top.toggled, self.opacity.valueChanged,
                    self.debug.toggled, *self.logging_prefs.signals()):
            sig.connect(self._changed)
        self.delete_btn.clicked.connect(self._delete)
    def refresh_devices(self) -> None:
        """Re-read real devices. Selection is kept by NAME, never by index."""
        want = self.values()["input"], self.values()["output"]
        devs = self._devs = self._devices_fn()
        self._names = {"in": [d["name"] for d in devs if d["max_input_channels"]],
                       "out": [d["name"] for d in devs if d["max_output_channels"]]}
        for box, names, w in ((self.input_box, self._names["in"], want[0]), (self.output_box, self._names["out"], want[1])):
            box.blockSignals(True)
            box.clear()
            box.addItems(names)
            box.setCurrentIndex(names.index(w) if w in names else -1)
            box.blockSignals(False)
        self._update_diag()
        self._update_delete()
    def values(self) -> dict[str, Any]:
        return {
            "input": self.input_box.currentText(), "output": self.output_box.currentText(),
            "mode": self.mode_box.currentData(), "session_memory": self.session_memory.isChecked(),
            "persistent_memory": self.persistent.isChecked(), **self.prefs.values(), **self.logging_prefs.values(),
            "font_size": self.font.value(), "show_en": self.show_en.isChecked(), "always_on_top": self.on_top.isChecked(),
            "mini_opacity": max(MIN_OPACITY, self.opacity.value() / 100), "debug": self.debug.isChecked(),
        }
    def report(self):
        v = self.values()
        return diagnose_routing(self._devs, {"input": v["input"], "output": v["output"]}, self._default_output_fn())
    def block_reason(self) -> str:
        """Plain Vietnamese reason of the FIRST failing routing check; '' when Start may be enabled."""
        failed = self.report().first_failure()
        return failed.text if failed else engine_status.model_problem()
    def valid(self) -> bool:
        return not self.block_reason()
    def set_running(self, running: bool) -> None:
        self._running = running
        w = {"input": self.input_box, "output": self.output_box, "mode": self.mode_box,
             "session_memory": self.session_memory, "persistent_memory": self.persistent}
        for key in LOCKED_WHILE_RUNNING:
            w[key].setEnabled(not running)
        self.prefs.set_running(running)
        self.logging_prefs.set_running(running)
        self.locked_note.setVisible(running)
        self._update_delete()
    def _update_diag(self) -> None:
        problem = engine_status.model_problem()
        self.diag.setText("\n".join([*self.report().lines(), *([problem] if problem else [])]))

    def _update_delete(self) -> None:
        on, note = md.delete_state(self._db_path, self._running, self._clear_fn)
        self.delete_btn.setEnabled(on and self._deleting is None)
        self.delete_note.setText(note)

    def _load_prefs(self) -> None:
        q = self._qs
        for box, key in ((self.input_box, "input"), (self.output_box, "output")):
            i = box.findText(str(q.value(key, "")))
            box.setCurrentIndex(i)
        self.mode_box.setCurrentIndex(max(0, self.mode_box.findData(q.value("mode", "hybrid"))))
        self.session_memory.setChecked(q.value("session_memory", True, type=bool))
        self.prefs.load(q)
        self.font.setValue(q.value("font_size", 28, type=int))
        self.show_en.setChecked(q.value("show_en", True, type=bool))
        self.on_top.setChecked(q.value("always_on_top", False, type=bool))
        self.opacity.setValue(max(int(MIN_OPACITY * 100), q.value("mini_opacity_pct", 100, type=int)))
        self.debug.setChecked(q.value("debug", False, type=bool))

    def _changed(self, *_: Any) -> None:
        if self._loading:
            return
        v = self.values()
        for key, val in v.items():
            if key in ("persistent_memory", "session_logging", "session_logging_transcripts",
                       "memory_domains", "memory_templates", "memory_preloaded"):
                continue  # privacy: opt-in is asked again on every launch, never stored
            self._qs.setValue("mini_opacity_pct" if key == "mini_opacity" else key,
                              round(val * 100) if key == "mini_opacity" else val)
        if self.memory_workspace and not self._running and not self.persistent.isChecked():
            self.memory_workspace.opt_out()
        self.prefs.save(self._qs)
        self._update_diag()
        self.settings_changed.emit(v)

    def _delete(self) -> None:
        if self._db_path is not None and self._clear_fn is not None:
            if self.memory_workspace is None:
                self.delete_note.setText(md.run_delete(self, self._db_path, self._clear_fn, self._confirm_fn))
                return
            if not self._confirm_fn(self, md.confirm_text(self._db_path)):
                return
            self.setEnabled(False)
            self._deleting = md.delete_async(self.memory_workspace, self._db_path, self._clear_fn)
            self._finish_delete()

    def _finish_delete(self) -> None:
        if not self._deleting.done():
            QTimer.singleShot(40, self, self._finish_delete)
            return
        future, self._deleting = self._deleting, None
        self.setEnabled(True)
        self._update_delete()
        try:
            self.delete_note.setText(future.result())
        except Exception as exc:
            self.delete_note.setText(f"Xóa thất bại: {exc}")
