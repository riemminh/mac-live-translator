"""Correlation ids and source text for translation job events (draft, fragment, final)."""

from __future__ import annotations


def source_en(text: str) -> dict[str, str]:
    """Source English under the key "en". SessionLogger drops that key unless transcript logging is on."""
    return {"en": text}


def job_ids(kind: str, seg_id: int, revision: int, stamp: float | int = 0) -> dict[str, object]:
    """Ids that let a log reader join a job's events; the session id is added by the emitter."""
    return {"job_id": f"{kind}-{seg_id}-{revision}-{int(stamp * 1000)}", "job_kind": kind,
            "segment_id": seg_id, "job_revision": revision}
