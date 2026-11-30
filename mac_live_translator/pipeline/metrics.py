"""Tracing and latency measurement helper functions."""

from __future__ import annotations

import hashlib
import time
from typing import Callable
from mac_live_translator.translation.models import Segment


def text_hash(text: str) -> str:
    """Short stable id of the text sent to a backend (no transcript is stored, only the hash)."""
    return hashlib.sha1(" ".join(text.casefold().split()).encode()).hexdigest()[:10]


def trace_id(emit: Callable[[str, dict], None], seg_id: int, stage: str, **extra: object) -> None:
    """Trace event for work that has a segment id but no Segment object (drafts, ASR decode)."""
    emit("trace", {"id": seg_id, "stage": stage, "at": time.monotonic(), **extra})


def trace(emit: Callable[[str, dict], None], seg: Segment, stage: str, **extra: object) -> None:
    """Emit a structured timing trace event for a segment milestone."""
    emit("trace", {
        "id": seg.id,
        "stage": stage,
        "at": time.monotonic(),
        "source_start": seg.started,
        **extra,
    })

