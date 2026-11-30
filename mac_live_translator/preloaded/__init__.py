"""Read-only curated phrase packs (Phase 04). See loader.load_preloaded."""

from mac_live_translator.preloaded.loader import (
    PreloadedEntry, PreloadedError, PreloadedHit, PreloadedSet, load_preloaded,
)

__all__ = ["PreloadedEntry", "PreloadedError", "PreloadedHit", "PreloadedSet", "load_preloaded"]
