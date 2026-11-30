"""Write benchmarks/fixtures/audio/manifest.json from the generated WAV files.

Run after generate.sh:  uv run --locked python -m benchmarks.make_manifest
"""

from __future__ import annotations

import json
import wave
from pathlib import Path

from benchmarks.common import file_sha256

AUDIO_DIR = Path(__file__).resolve().parent / "fixtures" / "audio"
GENERATOR = ("cd benchmarks/fixtures/audio && ./generate.sh  "
             "# say -v Samantha -f <sentences.txt + [[slnc 1200]]> ; "
             "afconvert -f WAVE -d LEI16@16000 -c 1")


def entry(wav_path: Path, text: str) -> dict:
    with wave.open(str(wav_path), "rb") as w:
        duration = w.getnframes() / w.getframerate()
        fmt = {"rate": w.getframerate(), "channels": w.getnchannels(), "bits": 8 * w.getsampwidth()}
    return {"file": wav_path.name, "text": text, "duration_s": round(duration, 2),
            "sha256": file_sha256(wav_path), "format": fmt, "generator_command": GENERATOR,
            "rights": "self-generated, no third-party rights"}


def main() -> None:
    text = (AUDIO_DIR / "sentences.txt").read_text(encoding="utf-8").strip()
    files = [entry(p, text) for p in sorted(AUDIO_DIR.glob("*.wav"))]
    (AUDIO_DIR / "manifest.json").write_text(
        json.dumps({"files": files}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(files)} file(s), total {sum(f['duration_s'] for f in files):.1f}s")


if __name__ == "__main__":
    main()
