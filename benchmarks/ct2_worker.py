"""CT2 opus-mt-en-vi worker. Run with /tmp/p05-venv/bin/python (no project imports).

  ct2_worker.py passes MODEL SET OUT           -> 5 timed passes, JSONL rows
  ct2_worker.py loop MODEL SET OUT STOP INTRA BEAM PREFIX -> translate set until STOP exists
"""

import json
import resource
import sys
import time
from pathlib import Path

PASSES = [(1, 4, 0), (2, 4, 0), (4, 4, 0), (2, 4, 1), (2, 1, 0)]  # intra, beam, prefix


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20  # bytes on macOS


class Engine:
    def __init__(self, model: str, intra: int) -> None:
        import ctranslate2
        import sentencepiece as spm
        t0 = time.perf_counter()
        self.tr = ctranslate2.Translator(model, device="cpu", compute_type="int8",
                                         inter_threads=1, intra_threads=intra)
        self.src = spm.SentencePieceProcessor(model_file=model + "/source.spm")
        self.tgt = spm.SentencePieceProcessor(model_file=model + "/target.spm")
        self.load_ms = (time.perf_counter() - t0) * 1000

    def run(self, en: str, beam: int, prefix: int) -> tuple[str, float]:
        t0 = time.perf_counter()
        toks = self.src.encode((">>vie<< " if prefix else "") + en, out_type=str) + ["</s>"]
        hyp = self.tr.translate_batch([toks], beam_size=beam, max_decoding_length=256)[0]
        vi = self.tgt.decode(hyp.hypotheses[0])
        return vi, (time.perf_counter() - t0) * 1000


def emit(fh, row: dict) -> None:
    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    fh.flush()


def main(argv: list[str]) -> int:
    mode, model, set_path, out = argv[0], argv[1], argv[2], argv[3]
    sents = json.loads(Path(set_path).read_text())["sentences"]
    with open(out, "x", encoding="utf-8") as fh:
        if mode == "passes":
            for intra, beam, prefix in PASSES:
                eng = Engine(model, intra)
                eng.run("Hello, thank you.", beam, prefix)  # untimed warm-up
                cfg = {"intra": intra, "beam": beam, "prefix": prefix}
                emit(fh, {"type": "load", **cfg, "load_ms": eng.load_ms})
                for i, s in enumerate(sents):
                    vi, ms = eng.run(s["en"], beam, prefix)
                    emit(fh, {"type": "req", **cfg, "idx": s["id"], "vi": vi, "total_ms": ms})
                    print(f"[ct2 i{intra} b{beam} p{prefix}] {i + 1}/{len(sents)} {ms:.1f} ms", flush=True)
                emit(fh, {"type": "rss", **cfg, "peak_rss_mb": rss_mb()})
        else:
            stop, intra, beam, prefix = Path(argv[4]), int(argv[5]), int(argv[6]), int(argv[7])
            eng = Engine(model, intra)
            eng.run("Hello, thank you.", beam, prefix)
            emit(fh, {"type": "ready", "peak_rss_mb": rss_mb()})
            while not stop.exists():
                for s in sents:
                    vi, ms = eng.run(s["en"], beam, prefix)
                    emit(fh, {"type": "req", "t": time.time(), "idx": s["id"], "total_ms": ms})
                    if stop.exists():
                        break
            emit(fh, {"type": "rss", "peak_rss_mb": rss_mb()})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
