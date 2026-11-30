"""Historical Gemma harness. A backend must be explicitly supplied by a test or caller."""

from __future__ import annotations

from typing import Callable

from benchmarks.fastmodel_core import JsonlAppender, progress
from benchmarks.run_text import one_request


def _translate() -> Callable:
    raise RuntimeError("Legacy Gemma benchmark retired. Use benchmarks.run_replay for EnViT5.")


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
