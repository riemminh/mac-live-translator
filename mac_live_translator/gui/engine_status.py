"""Read-only facts about the one translation engine, for Settings, Debug and the Start gate."""

from __future__ import annotations

from mac_live_translator.config import ENGINE_ID, ENVIT5_REVISION
from mac_live_translator.translation.model_files import ModelNotSetUp, check_model_dir


def engine_line() -> str:
    """Engine id and pinned revision (short). Nothing here is selectable."""
    return f"Engine dịch: {ENGINE_ID} · revision {ENVIT5_REVISION[:7]}"


def model_problem() -> str:
    """'' when the local model is set up; else the plain message with the exact setup command (never downloads)."""
    try:
        check_model_dir()
    except ModelNotSetUp as exc:
        return str(exc)
    return ""
