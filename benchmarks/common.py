"""Shared helpers for baseline benchmarks. Read-only use of production code."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path(__file__).resolve().parent / "out"
sys.path.insert(0, str(ROOT))


def sh(*cmd: str) -> str:
    """Run a command and return stripped stdout, or an error marker."""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return f"ERROR: {exc}"


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percentile(values: list[float], pct: float) -> float | None:
    """Linear-interpolated percentile; None when there is no data (never 0)."""
    if not values:
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * pct / 100
    low, high = int(pos), min(int(pos) + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def ollama_rss_mb() -> dict[str, float | None]:
    """Memory of loaded Ollama models via local /api/ps (size, size_vram in MB).

    Values are None when unavailable (e.g. `ps` is blocked in a sandbox).
    Process RSS is not sampled: report that as NOT MEASURED.
    """
    try:
        import requests
        with requests.Session() as s:
            s.trust_env = False
            models = s.get("http://127.0.0.1:11434/api/ps", timeout=3).json().get("models", [])
    except Exception:
        return {"ollama_rss_mb": None, "ollama_vram_mb": None}
    return {"ollama_rss_mb": round(sum(m.get("size", 0) for m in models) / 2**20, 1),
            "ollama_vram_mb": round(sum(m.get("size_vram", 0) for m in models) / 2**20, 1)}


def system_snapshot() -> dict[str, object]:
    """Environment record without secrets (no env vars, no user paths)."""
    return {
        "arch": platform.machine(),
        "python": platform.python_version(),
        "macos": sh("sw_vers", "-productVersion"),
        "cpu": sh("sysctl", "-n", "machdep.cpu.brand_string"),
        "ncpu": sh("sysctl", "-n", "hw.ncpu"),
        "ram_bytes": sh("sysctl", "-n", "hw.memsize"),
        "power": sh("pmset", "-g", "batt").splitlines()[0:1],
        "memory_free_pct": sh("memory_pressure").splitlines()[-1:],
        "git_head": sh("git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"),
        "ollama_version": sh("ollama", "--version").splitlines()[-1:],
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
