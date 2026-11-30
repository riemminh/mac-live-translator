"""CT2 INT8 VietAI/envit5-translation worker (EN->VI). Run with /tmp/f_envit5/bin/python.

Same CLI as ct2_worker.py (no project imports):
  f_envit5_worker.py passes MODEL SET OUT           -> timed passes, JSONL rows
  f_envit5_worker.py loop MODEL SET OUT STOP INTRA BEAM PREFIX
  f_envit5_worker.py one MODEL "English text" [BEAM] -> print one translation

Input format: "en: <text>" (model prefix tags the SOURCE language). PREFIX is
accepted for CLI parity and ignored; the "en: " tag is always added.
Output may echo "vi: "; it is stripped. Only sentencepiece + ctranslate2 are used.
"""

import json
import os
import resource
import sys
import time
from pathlib import Path

PASSES = [(1, 4), (2, 4), (4, 4), (2, 1)]  # intra_threads, beam
if os.environ.get('F_PASSES'):  # e.g. F_PASSES=2:4 -> only intra 2 beam 4
    PASSES = [tuple(map(int, p.split(':'))) for p in os.environ['F_PASSES'].split(',')]
SPECIAL = {"</s>", "<pad>", "<unk>"}


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20  # bytes on macOS


class Engine:
    def __init__(self, model: str, intra: int) -> None:
        import ctranslate2
        import sentencepiece as spm
        t0 = time.perf_counter()
        self.tr = ctranslate2.Translator(model, device="cpu", compute_type="int8",
                                         inter_threads=1, intra_threads=intra)
        self.sp = spm.SentencePieceProcessor(model_file=model + "/spiece.model")
        self.load_ms = (time.perf_counter() - t0) * 1000

    def run(self, en: str, beam: int) -> tuple[str, float]:
        t0 = time.perf_counter()
        toks = self.sp.encode("en: " + en.strip(), out_type=str) + ["</s>"]
        hyp = self.tr.translate_batch([toks], beam_size=beam, max_decoding_length=256)[0]
        pieces = [p for p in hyp.hypotheses[0] if p not in SPECIAL]
        vi = self.sp.decode(pieces).strip()
        if vi.lower().startswith("vi:"):
            vi = vi[3:].lstrip()
        return vi, (time.perf_counter() - t0) * 1000


def emit(fh, row: dict) -> None:
    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    fh.flush()


def main(argv: list[str]) -> int:
    mode, model = argv[0], argv[1]
    if mode == "one":
        eng = Engine(model, 2)
        print(eng.run(argv[2], int(argv[3]) if len(argv) > 3 else 1)[0])
        return 0
    sents = json.loads(Path(argv[2]).read_text())["sentences"]
    with open(argv[3], "x", encoding="utf-8") as fh:
        if mode == "passes":
            for intra, beam in PASSES:
                eng = Engine(model, intra)
                eng.run("Hello, thank you.", beam)  # untimed warm-up
                cfg = {"intra": intra, "beam": beam}
                emit(fh, {"type": "load", **cfg, "load_ms": eng.load_ms})
                for i, s in enumerate(sents):
                    vi, ms = eng.run(s["en"], beam)
                    emit(fh, {"type": "req", **cfg, "idx": s["id"], "vi": vi, "total_ms": ms})
                    print(f"[envit5 i{intra} b{beam}] {i + 1}/{len(sents)} {ms:.1f} ms", flush=True)
                emit(fh, {"type": "rss", **cfg, "peak_rss_mb": rss_mb()})
        else:
            stop, intra, beam = Path(argv[4]), int(argv[5]), int(argv[6])
            eng = Engine(model, intra)
            eng.run("Hello, thank you.", beam)
            emit(fh, {"type": "ready", "peak_rss_mb": rss_mb()})
            while not stop.exists():
                for s in sents:
                    vi, ms = eng.run(s["en"], beam)
                    emit(fh, {"type": "req", "t": time.time(), "idx": s["id"], "total_ms": ms})
                    if stop.exists():
                        break
            emit(fh, {"type": "rss", "peak_rss_mb": rss_mb()})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
