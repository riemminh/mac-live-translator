"""Turn Settings values (device NAMES, mode, memory opt-ins) into a pipeline `Config` at Start time."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mac_live_translator.memory.chain import DOMAINS
from mac_live_translator.config import Config, TRANSLATION_MODEL, WHISPER_MODEL

PERSISTENT_DB = Path.home() / "Library" / "Application Support" / "mac-live-translator" / "memory.db"


def find_device(devs: list[dict], name: str, key: str) -> int:
    """Index of the device with this exact name and direction; devices are matched by name, never by stale index."""
    for i, d in enumerate(devs):
        if d["name"] == name and d[key]:
            return i
    raise ValueError(f"Thiết bị '{name}' không còn tồn tại. Chọn lại trong Settings.")


def build_config(values: dict[str, Any], devs: list[dict], identity: Any, whisper_dir: str) -> Config:
    """`identity` is a callable index -> fingerprint (device_identity); `whisper_dir` the prepared model path."""
    i, o = find_device(devs, values["input"], "max_input_channels"), find_device(devs, values["output"], "max_output_channels")
    return Config(
        input_device=i, input_name=devs[i]["name"], output_device=o, output_name=devs[o]["name"],
        sample_rate=48_000, chunk_seconds=4.0, min_rms=0.004, voice="", whisper_model=whisper_dir,
        translation_model=TRANSLATION_MODEL, speak=False, max_lag=12.0, output_identity=identity(o),
        **memory_options(values),
    )


def memory_options(values: dict[str, Any]) -> dict[str, Any]:
    persistent = bool(values.get("persistent_memory"))
    domains = tuple(d for d in values.get("memory_domains", DOMAINS) if d in DOMAINS)
    memory = values.get("mode") == "hybrid" and bool(values.get("session_memory", True))
    return dict(
        memory_enabled=memory, memory_persistent=persistent and memory, memory_db_path=str(PERSISTENT_DB) if persistent and memory else "",
        memory_domains=domains, memory_templates=bool(values.get("memory_templates", True)),
        memory_preloaded=bool(values.get("memory_preloaded", True)),
        memory_session_cap=int(values.get("memory_session_cap", 2000)),
        memory_index_cap=int(values.get("memory_index_cap", 10_000)),
    )


def config_from_values(values: dict[str, Any]) -> Config:
    """Real-hardware factory. Runs on the pipeline thread (model preparation can be slow)."""
    from mac_live_translator.asr.whisper import prepare_whisper
    from mac_live_translator.audio.devices import device_identity, devices

    return build_config(values, devices(), device_identity, prepare_whisper(WHISPER_MODEL))
