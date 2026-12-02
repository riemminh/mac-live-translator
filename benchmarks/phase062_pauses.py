"""Phase 06.2 C: stress fixture. Stretch short in-sentence gaps of a TTS WAV to a longer pause.

  python -m benchmarks.phase062_pauses IN.wav OUT.wav [--pause-s 0.45] [--max-gap-s 0.6] [--squeeze-s 0.3]
Gaps between 0.04 s and max-gap-s of low energy become pause-s long. The 1.2 s sentence gaps stay.
Derived from the self-generated fixture only; no recorded audio.
"""

from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np

from benchmarks.replay_core import read_wav


def stretch(pcm: np.ndarray, rate: int, pause_s: float, max_gap_s: float, squeeze_s: float = 0.0, thr: float = 0.01) -> np.ndarray:
    win = int(rate * 0.02)
    quiet = [float(np.sqrt(np.mean(pcm[i:i + win] ** 2))) < thr for i in range(0, len(pcm) - win, win)]
    out: list[np.ndarray] = []
    i = 0
    while i < len(quiet):
        if not quiet[i]:
            out.append(pcm[i * win:(i + 1) * win])
            i += 1
            continue
        j = i
        while j < len(quiet) and quiet[j]:
            j += 1
        gap = (j - i) * 0.02
        n = int(pause_s * rate) if 0.04 <= gap <= max_gap_s else (j - i) * win
        if squeeze_s and gap > max_gap_s:
            n = int(squeeze_s * rate)  # long gaps (sentence ends) become short: continuous speech
        out.append(np.zeros(n, np.float32))
        i = j
    return np.concatenate(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--pause-s", type=float, default=0.45)
    ap.add_argument("--max-gap-s", type=float, default=0.6)
    ap.add_argument("--squeeze-s", type=float, default=0.0, help="shrink gaps longer than max-gap-s to this")
    a = ap.parse_args()
    pcm, rate = read_wav(Path(a.src))
    data = (np.clip(stretch(pcm, rate, a.pause_s, a.max_gap_s, a.squeeze_s), -1, 1) * 32767).astype("<i2")
    with wave.open(a.dst, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    print(f"{len(pcm) / rate:.1f}s -> {len(data) / rate:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
