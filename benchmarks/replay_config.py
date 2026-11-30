"""Replay memory configuration: explicit opt-in persistence, Phase 04 knobs, and the meta record."""

from __future__ import annotations

import argparse
from typing import Any


def add_memory_args(ap: argparse.ArgumentParser) -> None:
    """Flags default to production behaviour (no persistence, all Phase 04 knobs on)."""
    from mac_live_translator.config import Config
    d = Config.__dataclass_fields__
    ap.add_argument("--memory-db", default="", help="explicit tmp path: the only way to turn persistence on")
    ap.add_argument("--memory-domains", default=",".join(d["memory_domains"].default),
                    help="comma separated phrase/template domains (empty = none)")
    ap.add_argument("--templates", choices=("on", "off"), default="on")
    ap.add_argument("--preloaded", choices=("on", "off"), default="on")


def make_config(rate: int, args: Any, memory_on: bool):
    """Persistence only when --memory-db is given; the env var never changes the outcome."""
    from mac_live_translator.config import Config
    db = getattr(args, "memory_db", "") or ""
    domains = tuple(x.strip() for x in getattr(args, "memory_domains", "").split(",") if x.strip())
    return Config(input_device=-1, input_name="replay", output_device=-1, output_name="replay",
                  sample_rate=rate, memory_enabled=memory_on, memory_persistent=bool(db), memory_db_path=db,
                  memory_domains=domains, memory_templates=args.templates == "on",
                  memory_preloaded=args.preloaded == "on")


def memory_meta(cfg: Any, memory: Any) -> dict[str, Any]:
    """Which memory configuration produced the artifact (never the DB path)."""
    return {"memory_persistent": bool(getattr(memory, "persistent", None)), "memory_domains": list(cfg.memory_domains),
            "memory_templates": cfg.memory_templates, "memory_preloaded": cfg.memory_preloaded,
            "memory_policy": getattr(memory, "policy", None), "translation_model": cfg.translation_model}


def engine_meta() -> dict[str, Any]:
    """Which translation engine produced the artifact. Threads mirror translation/envit5.py (not exposed there)."""
    from mac_live_translator.config import ENGINE_ID, ENVIT5_REVISION
    from mac_live_translator.translation.envit5 import BEAM_SIZE, get_engine
    return {"engine_id": ENGINE_ID, "engine_revision": ENVIT5_REVISION, "engine_compute": "ct2-int8-cpu",
            "intra_threads": 2, "inter_threads": 1, "beam_size": BEAM_SIZE,  # shortcut: copied from envit5.py
            "engine_loads": get_engine().loads}
