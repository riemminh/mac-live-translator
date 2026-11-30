"""Unload a local Ollama model and verify it is really gone (for cold-start runs)."""

from __future__ import annotations

import time
from typing import Any, Callable

OLLAMA_URL = "http://127.0.0.1:11434"


def _session() -> Any:
    import requests
    s = requests.Session()
    s.trust_env = False  # local only: ignore proxy env vars
    return s


def loaded_names(http: Any, base: str = OLLAMA_URL) -> list[str]:
    """Names of models currently loaded according to /api/ps."""
    models = http.get(f"{base}/api/ps", timeout=3).json().get("models", [])
    return [m.get("name", "") for m in models] + [m.get("model", "") for m in models]


def unload_and_verify(
    model: str,
    http: Any = None,
    base: str = OLLAMA_URL,
    timeout_s: float = 20.0,
    poll_s: float = 0.5,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[bool, str]:
    """Send keep_alive=0, then poll /api/ps until `model` is gone or timeout.

    Returns (ok, reason). ok is True only if /api/ps no longer lists the model.
    """
    http = http or _session()
    try:
        http.post(f"{base}/api/generate", json={"model": model, "keep_alive": 0}, timeout=30)
    except Exception as exc:
        return False, f"unload request failed: {type(exc).__name__}: {exc}"[:200]
    deadline = clock() + timeout_s
    while True:
        try:
            if model not in loaded_names(http, base):
                return True, "unloaded"
        except Exception as exc:
            return False, f"/api/ps failed: {type(exc).__name__}: {exc}"[:200]
        if clock() >= deadline:
            return False, f"model still loaded after {timeout_s:.0f}s"
        sleep(poll_s)
