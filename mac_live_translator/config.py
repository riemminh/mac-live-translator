"""Configuration models, constants, and path helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# Model Defaults
WHISPER_MODEL = "mlx-community/whisper-small.en-mlx"
# Translation engine: VietAI/envit5-translation converted to CTranslate2 INT8, run fully offline.
ENGINE_ID = "envit5-ct2-int8"
ENVIT5_REPO = "VietAI/envit5-translation"
ENVIT5_REVISION = "840bc88104d5a4277af740eaedb024df8c3093e7"
# Created once by `python -m mac_live_translator.setup_model`; the runtime never downloads.
MODEL_DIR = Path.home() / "Library" / "Application Support" / "mac-live-translator" / "models" / ENGINE_ID
TRANSLATION_MODEL = ENGINE_ID  # informational only: there is exactly one engine, nothing selects it
CLAUDE_MODEL = "claude-haiku-5-5"
DEFAULT_VOICE = "Linh"

# Audio Pipeline Defaults
DEFAULT_SAMPLE_RATE = 48_000
TARGET_SAMPLE_RATE = 16_000
DEFAULT_CHUNK_SECONDS = 4.0
DEFAULT_MIN_RMS = 0.004
DEFAULT_MAX_LAG = 12.0

# Supported Document File Extensions
SUPPORTED_DOC_EXTENSIONS = {".md", ".markdown", ".txt"}


@dataclass
class Config:
    """Runtime configuration for audio capture and translation pipelines."""
    input_device: int
    input_name: str
    output_device: int
    output_name: str
    sample_rate: int = DEFAULT_SAMPLE_RATE
    chunk_seconds: float = DEFAULT_CHUNK_SECONDS
    min_rms: float = DEFAULT_MIN_RMS
    voice: str = DEFAULT_VOICE
    whisper_model: str = WHISPER_MODEL
    translation_model: str = TRANSLATION_MODEL
    speak: bool = False
    max_lag: float = DEFAULT_MAX_LAG
    output_identity: str = ""
    fast_preview: bool = True
    memory_enabled: bool = True  # False = LLM-only baseline (no lookups, no commits)
    memory_session_cap: int = 2000
    memory_persistent: bool = False  # explicit opt-in; False can never be overridden by env or path
    memory_db_path: str = ""  # used only when memory_persistent is True; "" then falls back to env MAC_LIVE_TRANSLATOR_MEMORY_DB
    memory_index_cap: int = 10_000
    memory_persist_unverified: bool = False  # True = also persist/reuse model output (not user-approved)
    memory_domains: tuple[str, ...] = ("daily", "interview", "workplace", "software")  # enabled phrase/template domains
    memory_templates: bool = True  # typed templates (needs memory_enabled and at least one domain)
    memory_preloaded: bool = True  # curated preloaded phrases (read-only)


def load_local_env() -> None:
    """Load key-value pairs from .env into os.environ if not already present."""
    import os
    for env_path in (Path(".env"), Path(__file__).resolve().parent / ".env"):
        if env_path.is_file():
            try:
                for line in env_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip("'\"")
                        if k and k not in os.environ:
                            os.environ[k] = v
            except Exception:
                pass


load_local_env()

