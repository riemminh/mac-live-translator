"""Shared helpers for baseline benchmarks. Read-only use of production code."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import time
import uuid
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


MIN_N_P95 = 20  # P95 on fewer samples is just the max; report "insufficient n"
MIN_N_P50 = 3


def min_n(pct: float) -> int:
    """Smallest sample size for which a percentile is reported."""
    return MIN_N_P95 if pct >= 95 else MIN_N_P50


def percentile(values: list[float], pct: float) -> float | None:
    """Linear-interpolated percentile; None when n is too small (never 0)."""
    if len(values) < min_n(pct):
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * pct / 100
    low, high = int(pos), min(int(pos) + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def loaded_model_mem_mb(models: list[dict] | None = None) -> dict[str, float | None]:
    """Loaded Ollama model size from /api/ps (MB). This is NOT process RSS.

    Values are None when /api/ps is unreachable. `models` can be injected for tests.
    """
    if models is None:
        try:
            import requests
            with requests.Session() as s:
                s.trust_env = False
                models = s.get("http://127.0.0.1:11434/api/ps", timeout=3).json().get("models", [])
        except Exception:
            return {"loaded_model_mem_mb": None, "loaded_model_vram_mb": None}
    return {"loaded_model_mem_mb": round(sum(m.get("size", 0) for m in models) / 2**20, 1),
            "loaded_model_vram_mb": round(sum(m.get("size_vram", 0) for m in models) / 2**20, 1)}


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


def new_run_id() -> str:
    return uuid.uuid4().hex[:8]


def out_path(prefix: str, run_id: str) -> Path:
    """Unique output name: timestamp + run id."""
    return OUT_DIR / f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}_{run_id}.jsonl"


def write_jsonl(path: Path, rows: list[dict]) -> None:
    """Write rows; refuses to overwrite an existing file (mode "x")."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
