"""Settings panel: devices, engine, memory, display. UI preferences only (QSettings); never transcripts."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QLabel, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

MIN_OPACITY = 0.35  # below this a Mini window is unreadable
VIRTUAL_OUT = ("blackhole", "multi-output", "aggregate", "soundflower", "loopback")
MODES = (("hybrid", "Hybrid (bộ nhớ + LLM)"), ("llm_only", "LLM-only (baseline)"))
LOCKED_WHILE_RUNNING = ("input", "output", "mode", "session_memory", "persistent_memory")
PERSIST_TEXT = (
    "Lưu các cặp câu EN→VI đã hoàn chỉnh vào một file trên máy này để dùng lại lần sau. "
    "Không có audio, không gửi lên mạng. Nút xóa chỉ đánh dấu xóa logic (dữ liệu có thể còn trên đĩa)."
)
ROUTING_HELP = "Cần BlackHole 2ch làm đầu vào, và macOS output đặt là Multi-Output Device (BlackHole + tai nghe)."


def default_devices() -> list[dict]:
    from mac_live_translator.audio.devices import devices  # lazy: sounddevice only needed at runtime
    return devices()


class SettingsPanel(QWidget):
    settings_changed = Signal(dict)

    def __init__(self, devices_fn: Callable[[], list[dict]] = default_devices,
                 settings: QSettings | None = None, delete_cb: Callable[[], None] | None = None) -> None:
        super().__init__()
        self._devices_fn, self._delete_cb = devices_fn, delete_cb
        self._qs = settings or QSettings("mac-live-translator", "focus-ui")
        self._running, self._loading = False, True
        self.input_box, self.output_box, self.mode_box = QComboBox(), QComboBox(), QComboBox()
        for key, label in MODES:
            self.mode_box.addItem(label, key)
        self.session_memory = QCheckBox("Bộ nhớ phiên (câu đã dịch dùng lại trong phiên)")
        self.session_memory.setChecked(True)
        self.persistent = QCheckBox("Lưu bộ nhớ lâu dài trên máy (tùy chọn, mặc định tắt)")
        self.persistent.setChecked(False)
        self.persist_note = QLabel(PERSIST_TEXT)
        self.persist_note.setWordWrap(True)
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
        self.diag = QLabel()
        self.diag.setWordWrap(True)
        self.help = QLabel(ROUTING_HELP)
        self.help.setWordWrap(True)
        self.locked_note = QLabel("Đang chạy: thay đổi thiết bị/engine/bộ nhớ áp dụng từ lần Start sau.")
        self.locked_note.setVisible(False)
        form = QFormLayout()
        for label, w in (("Đầu vào", self.input_box), ("Đầu ra", self.output_box), ("Chế độ dịch", self.mode_box),
                         ("", self.session_memory), ("", self.persistent), ("", self.persist_note),
                         ("", self.delete_btn), ("Cỡ chữ", self.font), ("", self.show_en), ("", self.on_top),
                         ("Độ mờ Mini", self.opacity), ("", self.debug)):
            form.addRow(label, w)
        lay = QVBoxLayout(self)
        for w in (self.help, self.diag, self.locked_note):
            lay.addWidget(w)
        lay.addLayout(form)
        self.refresh_devices()
        self._load_prefs()
        self._loading = False
        for sig in (self.input_box.currentIndexChanged, self.output_box.currentIndexChanged,
                    self.mode_box.currentIndexChanged, self.session_memory.toggled, self.persistent.toggled,
                    self.font.valueChanged, self.show_en.toggled, self.on_top.toggled, self.opacity.valueChanged,
                    self.debug.toggled):
            sig.connect(self._changed)
        self.delete_btn.clicked.connect(self._delete)

    def refresh_devices(self) -> None:
        """Re-read real devices. Selection is kept by NAME, never by index."""
        want = self.values()["input"], self.values()["output"]
        devs = self._devices_fn()
        self._names = {"in": [d["name"] for d in devs if d["max_input_channels"]],
                       "out": [d["name"] for d in devs if d["max_output_channels"]]}
        for box, names, w in ((self.input_box, self._names["in"], want[0]), (self.output_box, self._names["out"], want[1])):
            box.blockSignals(True)
            box.clear()
            box.addItems(names)
            box.setCurrentIndex(names.index(w) if w in names else -1)
            box.blockSignals(False)
        self._update_diag()

    def values(self) -> dict[str, Any]:
        return {
            "input": self.input_box.currentText(), "output": self.output_box.currentText(),
            "mode": self.mode_box.currentData(), "session_memory": self.session_memory.isChecked(),
            "persistent_memory": self.persistent.isChecked(), "font_size": self.font.value(),
            "show_en": self.show_en.isChecked(), "always_on_top": self.on_top.isChecked(),
            "mini_opacity": max(MIN_OPACITY, self.opacity.value() / 100), "debug": self.debug.isChecked(),
        }

    def valid(self) -> bool:
        """True when Start may be enabled: BlackHole 2ch in, a physical (non-virtual) device out."""
        v = self.values()
        return "blackhole 2ch" in v["input"].casefold() and bool(v["output"]) and \
            not any(w in v["output"].casefold() for w in VIRTUAL_OUT)

    def set_running(self, running: bool) -> None:
        self._running = running
        w = {"input": self.input_box, "output": self.output_box, "mode": self.mode_box,
             "session_memory": self.session_memory, "persistent_memory": self.persistent}
        for key in LOCKED_WHILE_RUNNING:
            w[key].setEnabled(not running)
        self.locked_note.setVisible(running)

    def _update_diag(self) -> None:
        ins, outs = self._names["in"], self._names["out"]
        bh = any("blackhole 2ch" in n.casefold() for n in ins)
        mo = any("multi-output" in n.casefold() for n in outs)
        self.diag.setText(f"BlackHole 2ch: {'có' if bh else 'KHÔNG thấy'} · Multi-Output Device: "
                          f"{'có' if mo else 'KHÔNG thấy'} · Thiết bị vào {len(ins)}, ra {len(outs)}")

    def _load_prefs(self) -> None:
        q = self._qs
        for box, key in ((self.input_box, "input"), (self.output_box, "output")):
            i = box.findText(str(q.value(key, "")))
            box.setCurrentIndex(i)
        self.mode_box.setCurrentIndex(max(0, self.mode_box.findData(q.value("mode", "hybrid"))))
        self.session_memory.setChecked(q.value("session_memory", True, type=bool))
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
            if key == "persistent_memory":
                continue  # privacy: opt-in is asked again on every launch, never stored
            self._qs.setValue("mini_opacity_pct" if key == "mini_opacity" else key,
                              round(val * 100) if key == "mini_opacity" else val)
        self._update_diag()
        self.settings_changed.emit(v)

    def _delete(self) -> None:
        if self._delete_cb is not None:
            self._delete_cb()
