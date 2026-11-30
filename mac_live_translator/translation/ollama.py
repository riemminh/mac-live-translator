# legacy: shim for legacy CLI and old benchmarks only; runtime imports translation.envit5.
"""Compatibility shim: Ollama and TranslateGemma are gone, names now map to the EnViT5 engine.

Kept only because reconcile_job.py, pipeline/live.py and the legacy CLI still import these names.
Delete once they import mac_live_translator.translation.envit5 directly.
"""

from mac_live_translator.translation.envit5 import (  # noqa: F401
    TranslationCancelled,
    check_ready as check_ollama,
    translate,
    translate_stream,
)
