"""TranslateGemma via the production translate_stream (Ollama, local). Needs Ollama running."""

from __future__ import annotations

import threading
import time
from typing import Callable

from benchmarks.fastmodel_core import JsonlAppender, progress
from benchmarks.run_text import one_request


def _translate() -> Callable:
    from mac_live_translator.translation.ollama import translate_stream
    return translate_stream


def run_pass(sents: list[dict], model: str, sink: JsonlAppender, label: str,
             translate: Callable | None = None, warm: bool = True) -> list[dict]:
    """One untimed warm-up, then each sentence once. Rows are appended as they finish."""
    tr = translate or _translate()
    if warm:
        one_request(tr, "Hello, thank you.", model, "warmup", 0, -1)
    rows = []
    for i, s in enumerate(sents):
        row = {"type": "req", "label": label, "idx": s["id"], **one_request(tr, s["en"], model, "warm", 0, s["id"])}
        row["total_ms"] = row.get("total_s", 0) * 1000 if row.get("ok") else None
        sink.write(row)
        rows.append(row)
        progress(label, i, len(sents), row["total_ms"] or 0.0)
    return rows


def start_loop(sents: list[dict], model: str, stop: threading.Event, translate: Callable | None = None):
    """Background loop translating the set until `stop`; returns (thread, rows)."""
    tr = translate or _translate()
    rows: list[dict] = []

    def work() -> None:
        while not stop.is_set():
            for s in sents:
                if stop.is_set():
                    return
                r = one_request(tr, s["en"], model, "loop", 0, s["id"])
                if r.get("ok"):
                    rows.append({"t": time.time(), "idx": s["id"], "total_ms": r["total_s"] * 1000})

    th = threading.Thread(target=work, daemon=True)
    th.start()
    return th, rows
