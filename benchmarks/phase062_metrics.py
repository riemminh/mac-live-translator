"""Phase 06.2 C: ASR boundary metrics from a replay JSONL (read-only, no inference).

  python -m benchmarks.phase062_metrics benchmarks/out/replay_<ts>_<id>.jsonl [--ref sentences.txt]
Times are seconds. voiced_end is the last voiced audio of a segment (replay clock).
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from pathlib import Path

REF = Path(__file__).parent / "fixtures" / "audio" / "sentences.txt"
FORCED_AUDIO_S = 6.95  # a final decode over this much audio came from the 7 s cut-off


def words(text: str) -> list[str]:
    return re.findall(r"[\w']+", text.casefold())


def pct(xs: list[float], p: float) -> float | None:
    return round(sorted(xs)[min(len(xs) - 1, int(p * len(xs)))], 3) if xs else None


def analyze(rows: list[dict], ref_text: str) -> dict:
    first_vi: dict[int, float] = {}
    final_vi: dict[int, float] = {}
    final_en: dict[int, str] = {}
    onset: dict[int, float] = {}
    voiced_end: dict[int, float] = {}
    audio_s: dict[int, float] = {}
    decode_ms: list[float] = []
    decodes = 0
    for r in rows:
        d, t, e = r["data"], r["t"], r["event"]
        if e == "english_final":
            final_en[d["id"]] = d["text"]
            onset[d["id"]] = t - d["latency"]
        elif e == "vietnamese_partial":
            first_vi.setdefault(d["id"], t)
        elif e == "vietnamese_final":
            final_vi.setdefault(d["id"], t)
            first_vi.setdefault(d["id"], t)
        elif e == "trace" and d.get("stage") == "asr_decode" and not d.get("reused"):
            decode_ms.append(d["ms"])
            decodes += 1
            if d.get("final"):
                audio_s[d["id"]] = d["audio_s"]
        elif e == "trace" and d.get("stage") == "speech_end":
            voiced_end[d["id"]] = t - (d["at"] - d["voiced_end"])
    ids = sorted(final_en)
    a = [first_vi[i] - onset[i] for i in ids if i in first_vi]
    b = [final_vi[i] - voiced_end[i] for i in ids if i in final_vi and i in voiced_end]
    c = [final_vi[i] - onset[i] for i in ids if i in final_vi]
    forced = [i for i in ids if audio_s.get(i, 0) >= FORCED_AUDIO_S]
    got, want = words(" ".join(final_en[i] for i in ids)), words(ref_text)
    missing = [w for w in want if w not in got] if want else []
    return {
        "segments": len(ids), "forced_cuts": len(forced), "natural_cuts": len(ids) - len(forced),
        "onset_to_first_vi_p50": pct(a, 0.5), "onset_to_final_vi_p50": pct(c, 0.5),
        "voiced_end_to_final_vi_p50": pct(b, 0.5), "voiced_end_to_final_vi_max": round(max(b), 3) if b else None,
        "final_vi_missing": sorted(set(ids) - set(final_vi)),
        "ref_words": len(want), "final_words": len(got), "ref_words_missing": missing,
        "whisper_decodes": decodes, "decode_ms_p50": pct(decode_ms, 0.5),
        "decode_ms_mean": round(statistics.fmean(decode_ms), 1) if decode_ms else None,
        "decode_busy_s": round(sum(decode_ms) / 1000, 2),
        "finals_en": [final_en[i] for i in ids],
    }


def main(argv: list[str]) -> int:
    ref = Path(argv[argv.index("--ref") + 1]) if "--ref" in argv else REF
    path = Path(argv[0])
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    print(json.dumps(analyze(rows, ref.read_text(encoding="utf-8")), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
