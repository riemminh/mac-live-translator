"""Location and integrity check of the one local translation model (offline: never downloads)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from mac_live_translator.config import ENGINE_ID, ENVIT5_REVISION, MODEL_DIR

MANIFEST = "manifest.json"
REQUIRED = ("model.bin", "spiece.model", "shared_vocabulary.json", "config.json")
SETUP_COMMAND = "uv run --locked --group setup python -m mac_live_translator.setup_model"


class ModelNotSetUp(RuntimeError):
    """The CT2 model directory is missing or does not match the pinned revision."""


def check_model_dir(model_dir: Path = MODEL_DIR) -> Path:
    """Return model_dir when it holds the pinned model, else raise ModelNotSetUp with the fix."""
    hint = f"Translation model not set up at {model_dir}. Run: {SETUP_COMMAND}"
    manifest = model_dir / MANIFEST
    if not manifest.is_file() or any(not (model_dir / name).is_file() for name in REQUIRED):
        raise ModelNotSetUp(hint)
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ModelNotSetUp(f"{hint} (unreadable manifest: {exc})") from exc
    if not isinstance(data, dict) or data.get("engine_id") != ENGINE_ID or data.get("revision") != ENVIT5_REVISION:
        raise ModelNotSetUp(f"{hint} (manifest does not match engine {ENGINE_ID} revision {ENVIT5_REVISION[:7]})")
    return model_dir


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_model_dir(model_dir: Path) -> Path:
    path = check_model_dir(model_dir)
    try:
        expected = json.loads((path / MANIFEST).read_text(encoding="utf-8"))["model_bin_sha256"]
        if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
            raise ValueError("invalid SHA-256")
        if sha256_of(path / "model.bin") != expected:
            raise ValueError("model.bin SHA-256 mismatch")
    except (OSError, ValueError, KeyError) as exc:
        raise ModelNotSetUp(f"Model integrity check failed: {exc}. Run: {SETUP_COMMAND}") from exc
    return path
