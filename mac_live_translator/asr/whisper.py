"""MLX Whisper model preparation and local speech transcription wrapper."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
import numpy as np

from mac_live_translator.config import WHISPER_MODEL, WHISPER_REVISION
from mac_live_translator.translation.model_files import SETUP_COMMAND, sha256_of

ASR_RATE = 16_000
WHISPER_SHA256 = {
    "config.json": "40028e43687458e79ba89cc16bf14184c5414a5cbc00fd511f8f78d138647afd",
    "weights.npz": "1bb29b030aca711a035f7a084a0eefac6251ecc2bdd356fa748858fbad082f5a",
}


@lru_cache(maxsize=4)
def _verify_snapshot(path: Path) -> str:
    for name, expected in WHISPER_SHA256.items():
        if sha256_of(path / name) != expected:
            raise ValueError(f"{name} SHA-256 mismatch")
    return str(path)


@lru_cache(maxsize=4)
def prepare_whisper(repo: str) -> str:
    """Resolve and verify the pinned MLX snapshot using local files only."""
    try:
        path = Path(repo).expanduser()
        if not path.is_dir():
            if repo != WHISPER_MODEL:
                raise ValueError(f"expected {WHISPER_MODEL} or its verified local directory")
            from huggingface_hub import snapshot_download
            path = Path(snapshot_download(repo_id=repo, revision=WHISPER_REVISION, local_files_only=True))
        return _verify_snapshot(path.resolve())
    except Exception as exc:
        raise RuntimeError(f"Whisper model unavailable: {exc}. Run: {SETUP_COMMAND} --with-whisper") from exc


def transcribe(audio: np.ndarray, model_path: str) -> str:
    """Execute local English ASR with MLX Whisper without conditioning on previous text."""
    local_path = prepare_whisper(model_path)
    import mlx_whisper
    result = mlx_whisper.transcribe(
        audio,
        path_or_hf_repo=local_path,
        language="en",
        condition_on_previous_text=False,
        temperature=0.0,
        verbose=None,
    )
    return re.sub(r"\s+", " ", str(result.get("text", ""))).strip()

