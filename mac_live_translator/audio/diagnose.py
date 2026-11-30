"""Pure routing diagnosis from a device list (no audio is opened, nothing is played)."""

from __future__ import annotations

from dataclasses import dataclass, field

OK, WARN, FAIL, UNKNOWN = "ok", "warn", "fail", "unknown"
VIRTUAL = ("blackhole", "multi-output", "aggregate", "soundflower", "loopback")
NOT_VERIFIABLE = (
    "Thành viên của Multi-Output (có BlackHole + tai nghe không): API không đọc được, kiểm tra trong Audio MIDI Setup.",
    "Âm lượng, mute và việc cuộc gọi thật sự phát ra output hệ thống.",
)
MARK = {OK: "✔", WARN: "⚠", FAIL: "✖", UNKNOWN: "?"}


@dataclass(frozen=True)
class Check:
    key: str
    status: str  # ok | warn | fail | unknown
    text: str  # plain Vietnamese, says what to do when not ok


@dataclass(frozen=True)
class RoutingReport:
    checks: tuple[Check, ...] = field(default_factory=tuple)

    def first_failure(self) -> Check | None:
        return next((c for c in self.checks if c.status == FAIL), None)

    def lines(self) -> list[str]:
        return [f"{MARK[c.status]} {c.text}" for c in self.checks] + ["Không kiểm tra được: " + " ".join(NOT_VERIFIABLE)]


def _has(devs: list[dict], word: str, key: str) -> bool:
    return any(word in d["name"].casefold() and d[key] for d in devs)


def diagnose_routing(devices: list[dict], selection: dict[str, str], default_output: str | None) -> RoutingReport:
    """`selection` has the chosen "input"/"output" device NAMES; `default_output` is the macOS output name or None."""
    ins = [d["name"] for d in devices if d["max_input_channels"]]
    outs = [d["name"] for d in devices if d["max_output_channels"]]
    inp, out = selection.get("input", ""), selection.get("output", "")
    bh = _has(devices, "blackhole 2ch", "max_input_channels")
    mo = _has(devices, "multi-output", "max_output_channels")
    c: list[Check] = []
    add = lambda k, s, t: c.append(Check(k, s, t))  # noqa: E731
    add("blackhole", OK if bh else FAIL, "Có BlackHole 2ch." if bh else
        "Không thấy BlackHole 2ch. Cài BlackHole 2ch rồi mở lại app.")
    add("multi_output", OK if mo else FAIL, "Có Multi-Output Device." if mo else
        "Không thấy Multi-Output Device. Tạo trong Audio MIDI Setup (BlackHole 2ch + tai nghe).")
    if not inp:
        add("input", FAIL, "Chưa chọn thiết bị vào. Chọn BlackHole 2ch.")
    elif inp not in ins:
        add("input", FAIL, f"Thiết bị vào '{inp}' không còn. Chọn lại.")
    elif "blackhole 2ch" not in inp.casefold():
        add("input", FAIL, f"Thiết bị vào là '{inp}'. Phải là BlackHole 2ch.")
    else:
        add("input", OK, f"Đầu vào: {inp}.")
    if not out:
        add("output", FAIL, "Chưa chọn thiết bị ra. Chọn tai nghe thật.")
    elif out not in outs:
        add("output", FAIL, f"Thiết bị ra '{out}' không còn. Chọn lại.")
    elif "blackhole" in out.casefold():
        add("output", FAIL, f"Đầu ra là '{out}' (BlackHole). Chọn tai nghe thật, nếu không sẽ bị vọng.")
    elif any(w in out.casefold() for w in VIRTUAL):
        add("output", FAIL, f"Đầu ra '{out}' là thiết bị ảo. Chọn tai nghe thật.")
    else:
        add("output", OK, f"Đầu ra: {out}.")
    if default_output is None:
        add("default_output", UNKNOWN, "Không đọc được output mặc định của macOS. Xem System Settings > Sound.")
    elif "multi-output" in default_output.casefold():
        add("default_output", OK, f"Output macOS: {default_output}.")
    else:
        add("default_output", WARN, f"Output macOS là '{default_output}', không phải Multi-Output. "
            "Âm cuộc gọi sẽ không vào BlackHole. Đổi trong System Settings > Sound.")
    add("members", UNKNOWN, "Không kiểm tra được thành viên Multi-Output, kiểm tra trong Audio MIDI Setup.")
    bhd = next((d for d in devices if "blackhole 2ch" in d["name"].casefold() and d["max_input_channels"]), None)
    if bhd is None:
        add("format", UNKNOWN, "Chưa có BlackHole để kiểm tra kênh và sample rate.")
    else:
        ch, sr = int(bhd["max_input_channels"]), bhd.get("default_samplerate")
        note = f"BlackHole: {ch} kênh vào" + (f", {int(sr)} Hz (app dùng 48000 Hz)." if sr else ".")
        add("format", OK if ch >= 2 else WARN, note if ch >= 2 else note + " Cần 2 kênh.")
    return RoutingReport(tuple(c))
