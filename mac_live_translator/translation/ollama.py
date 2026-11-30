# Legacy CLI only. Historical benchmark entrypoints reject Gemma inference.
"""Compatibility aliases for the legacy CLI."""

from mac_live_translator.translation.envit5 import (  # noqa: F401
    TranslationCancelled,
    check_ready as check_ollama,
    translate,
    translate_stream,
)
