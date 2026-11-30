"""Real-platform UI smoke (run on a Mac with a GUI session; NOT a unit test).

Opens the real MainWindow with the real Qt platform plugin and the real device list, feeds it RECORDED events from a
replay artifact (replayed recorded events, not live capture), exercises the controls and grabs screenshots.
It never starts audio capture and never calls Ollama/Whisper.

    uv run --locked python -m benchmarks.ui_smoke --events benchmarks/out/<replay>.jsonl --out <dir>
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import QSettings, Qt, qVersion
from PySide6.QtWidgets import QApplication

from mac_live_translator.gui.main_window import MainWindow

SKIP = {"meta", "feed_start", "feed_end", "replay_summary", "end"}
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}", flush=True)


def pump(app: QApplication, ms: int = 120) -> None:
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def shot(app: QApplication, widget, out: Path, name: str) -> None:
    pump(app, 150)
    path = out / f"{name}.png"
    widget.grab().save(str(path), "PNG")
    print(f"SHOT  {path.name}  {path.stat().st_size} bytes  {widget.width()}x{widget.height()}", flush=True)


PASS1_END_S = 50.0  # the artifact holds two passes; pass 1 is the first ~50 s
CLOCK_FIELDS = ("source_start", "at", "received_at")


def load_events(path: Path) -> list[tuple[float, str, dict]]:
    """(recorded time offset, kind, data) of pass 1. Clock fields from the recording process are shifted by one
    constant onto this process's monotonic clock, so recorded deltas are kept and no value is invented."""
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    rows = [r for r in rows if r["event"] not in SKIP and r["t"] <= PASS1_END_S]
    starts = [r["data"]["source_start"] for r in rows if r["data"].get("source_start") is not None]
    shift = time.monotonic() - min(starts) if starts else 0.0
    out = []
    for r in rows:
        data = {k: (v + shift if k in CLOCK_FIELDS and isinstance(v, (int, float)) else v) for k, v in r["data"].items()}
        out.append((r["t"], r["event"], data))
    return out


def feed(app: QApplication, win: MainWindow, events: list[tuple[float, str, dict]]) -> None:
    """Put events in the real buffer at their recorded pace (1x); the window's own drain() applies them."""
    t0 = time.monotonic()
    for t, kind, data in events:
        while time.monotonic() - t0 < t:
            win.drain()
            app.processEvents()
            time.sleep(0.005)
        win.runner.buffer.put(kind, data)
    for _ in range(40):  # drain() takes <= 200 events per call
        win.drain()
        app.processEvents()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    print(f"platform_plugin={app.platformName()} Qt={qVersion()} PySide6={pyside_version}", flush=True)
    if app.platformName() in ("offscreen", "minimal"):
        print("NOT RUN: no real GUI platform plugin available")
        return 2
    tmp = tempfile.mkdtemp(prefix="ui_smoke_")
    win = MainWindow(settings=QSettings(str(Path(tmp) / "smoke.ini"), QSettings.IniFormat))
    win.show()
    pump(app, 400)
    check("focus opens at default size", (win.width(), win.height()) == (680, 440), f"{win.width()}x{win.height()}")
    check("Focus is the current view", win.stack.currentWidget() is win.focus)
    ok_devices = win.settings.input_box.count() > 0 and win.settings.output_box.count() > 0
    names_in = [win.settings.input_box.itemText(i) for i in range(win.settings.input_box.count())]
    names_out = [win.settings.output_box.itemText(i) for i in range(win.settings.output_box.count())]
    check("settings lists real devices", ok_devices, f"in={names_in} out={names_out}")
    valid = win.settings.valid()
    start_on = win.focus.header.start_btn.isEnabled()
    check("Start enabled iff routing valid", valid == start_on, f"valid={valid} start_enabled={start_on} "
          f"status='{win.focus.header.status.text()}'")
    check("persistent memory default OFF", not win.settings.persistent.isChecked())
    win.resize(100, 100)
    pump(app)
    check("min size enforced", (win.width(), win.height()) == (420, 250), f"{win.width()}x{win.height()}")
    win.resize(900, 600)
    pump(app)
    check("resize works", (win.width(), win.height()) == (900, 600), f"{win.width()}x{win.height()}")
    win.resize(680, 440)
    pump(app)
    shot(app, win, args.out, "01_focus_idle_real_devices")
    events = load_events(args.events)
    n_before = len(win.ui.history.rows)
    feed(app, win, events)
    snap = win.ui.snapshot()
    check("recorded events applied", snap.history_len > n_before, f"history_len={snap.history_len}")
    check("no draft in confirmed history",
          all(r.state in ("confirmed", "incomplete") for r in win.ui.history.rows))
    shot(app, win, args.out, "02_focus_replayed_events")
    win.focus.hide_en_btn.click()
    pump(app)
    check("hide EN", not win.focus.caption.show_en and win.focus.caption.en.isHidden())
    shot(app, win, args.out, "03_focus_hide_en")
    win.focus.hide_en_btn.click()
    win.settings.font.setValue(40)
    pump(app)
    check("font change applies", win.focus.caption.vi_px == 40, f"vi_px={win.focus.caption.vi_px}")
    long_ev = [("english_final", {"id": 900, "text": " ".join(["This is a very long recorded sentence"] * 6)}),
               ("vietnamese_final", {"id": 900, "text": " ".join(["Đây là một câu rất dài đã ghi lại"] * 6),
                                     "revision": 0, "status": "final"})]
    check("long-text screenshot source", True, "built from recorded-event sentences repeated; layout test only")
    feed(app, win, [(0.0, k, d) for k, d in long_ev])
    shot(app, win, args.out, "04_focus_long_text_wrap")
    win.settings.font.setValue(26)
    win.focus.freeze_btn.click()
    pump(app)
    check("Freeze toggles", win.ui.snapshot().frozen and win.focus.freeze_btn.text() == "Resume")
    win.focus.freeze_btn.click()
    pump(app)
    check("Resume toggles", not win.ui.snapshot().frozen)
    check("no pipeline started by UI actions", win.runner.starts == 0)
    win.focus.history_btn.click()
    pump(app)
    check("History opens", win.stack.currentWidget() is win.history)
    win.history.search.setText("budget")
    pump(app)
    shown = win.history.list.count()
    check("History search filters", 0 < shown < len(win.ui.history.rows), f"{shown}/{len(win.ui.history.rows)}")
    shot(app, win, args.out, "05_history_search")
    win.history.copy_all()
    clip = QApplication.clipboard().text()
    check("History copy puts text on clipboard", bool(clip) and "budget" in clip.lower(), f"{len(clip)} chars")
    win.history.search.setText("")
    win.history.back_btn.click()
    pump(app)
    win.focus.header.pin_btn.click()
    pump(app)
    check("Pin sets stay-on-top", bool(win.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
    win.focus.header.pin_btn.click()
    pump(app)
    win.settings.opacity.setValue(60)
    win.focus.header.mini_btn.click()
    pump(app, 300)
    check("Mini opens and Focus hides", win.mini.isVisible() and not win.isVisible())
    check("Mini opacity applied", abs(win.mini.windowOpacity() - win.settings.values()["mini_opacity"]) < 0.02,
          f"{win.mini.windowOpacity():.2f}")
    check("Mini does not take focus (WA_ShowWithoutActivating)",
          win.mini.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating), f"active={win.mini.isActiveWindow()}")
    shot(app, win.mini, args.out, "06_mini")
    win.mini.back_btn.click()
    pump(app, 300)
    check("Mini closes and Focus returns", win.isVisible() and not win.mini.isVisible())
    win.focus.header.settings_btn.click()
    pump(app)
    check("Settings opens", win.stack.currentWidget() is win.settings_page)
    shot(app, win, args.out, "07_settings_real_devices")
    win.settings_page.back_btn.click()
    win.focus.debug_btn.click()
    pump(app, 400)
    win._push_metrics()
    pump(app, 400)
    check("Debug drawer opens", win.drawer.toggle.isChecked(), win.drawer.body.text().replace("\n", " | ")[:200])
    shot(app, win, args.out, "08_debug_open")
    win.focus.debug_btn.click()
    win.ui.apply_event("error", {"text": "Synthetic error event used only to draw the error state", "fatal": True})
    win._set_phase("error")
    win.focus.set_banner(win.ui.snapshot().banner)
    pump(app)
    shot(app, win, args.out, "09_error_state_synthetic")
    win.close()
    failed = [r for r in RESULTS if not r[1]]
    print(f"SUMMARY pass={len(RESULTS) - len(failed)} fail={len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
