"""Offline verification of the pinned EnViT5 CT2 installation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from mac_live_translator.config import ENGINE_ID, ENVIT5_REVISION, MODEL_DIR

MANIFEST = "manifest.json"
EXPECTED_SHA256 = {
    "model.bin": "aa117dc06b26f018f1ae8a89f99af4f369c0a26a6bac543f575bce0c62bd2f08",
    "spiece.model": "3b4eda923bbac1726e8fda66254a8783ecc705be5577149ee8c98074efdb5de5",
    "shared_vocabulary.json": "b56d333d8248f1ea3bed8194fb087780f5cc4eb7b187af32221c3caca242102d",
    "config.json": "99fa08f9ae4fe585ace28258a3420d4d19d59e2b99d3e8dd2bc7dff70aa408cf",
}
REQUIRED = tuple(EXPECTED_SHA256)
SETUP_COMMAND = "uv run --locked --group setup python -m mac_live_translator.setup_model"


class ModelNotSetUp(RuntimeError):
    """The pinned local model is missing or failed verification."""


def _manifest(model_dir: Path) -> dict[str, str]:
    try:
        data = json.loads((model_dir / MANIFEST).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("engine_id") != ENGINE_ID or data.get("revision") != ENVIT5_REVISION:
            raise ValueError(f"expected {ENGINE_ID} revision {ENVIT5_REVISION[:7]}")
        checksums = data.get("sha256")
        if not isinstance(checksums, dict):
            raise ValueError("manifest needs a checksum for every required file")
        for name in REQUIRED:
            if not (model_dir / name).is_file():
                raise ValueError(f"missing {name}")
            if checksums.get(name) != EXPECTED_SHA256[name]:
                raise ValueError(f"manifest lacks the pinned SHA-256 for {name}")
    except (OSError, ValueError) as exc:
        raise ModelNotSetUp(f"Invalid translation model at {model_dir}: {exc}. Run: {SETUP_COMMAND}") from exc
    return checksums


def check_model_dir(model_dir: Path = MODEL_DIR) -> Path:
    """Check availability and manifest structure without hashing weights (UI preflight)."""
    _manifest(model_dir)
    return model_dir


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_model_dir(model_dir: Path) -> Path:
    checksums = _manifest(model_dir)
    try:
        for name in REQUIRED:
            if sha256_of(model_dir / name) != checksums[name]:
                raise ValueError(f"{name} SHA-256 mismatch")
    except (OSError, ValueError) as exc:
        raise ModelNotSetUp(f"Model integrity check failed at {model_dir}: {exc}. Run: {SETUP_COMMAND}") from exc
    return model_dir
