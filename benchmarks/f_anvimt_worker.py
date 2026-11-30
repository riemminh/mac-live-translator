"""ONNX Runtime Phitran21/AnViMt worker (EN->VI, BART 6+6, greedy). Run with /tmp/f_anvimt/bin/python.

Same CLI as ct2_worker.py (no project imports):
  f_anvimt_worker.py passes MODEL SET OUT           -> timed passes, JSONL rows
  f_anvimt_worker.py loop MODEL SET OUT STOP INTRA BEAM PREFIX
  f_anvimt_worker.py one MODEL "English text"       -> print one translation

MODEL dir holds encoder_model.onnx, decoder_model.onnx, spm.model.
Input: [BOS=2] + spm ids + [EOS=3], no text prefix. Decoding is greedy only
(no beam search in the published recipe): BEAM must be 1. PREFIX is ignored.
shortcut: no KV cache (decoder_with_past_model.onnx is not published), so each
step re-runs the whole decoder prefix; fine for short sentences (<= ~40 tokens).
"""

import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np

PASSES = [(1, 1), (2, 1), (4, 1)]  # intra_threads, beam
if os.environ.get('F_PASSES'):  # e.g. F_PASSES=2:4 -> only intra 2 beam 4
    PASSES = [tuple(map(int, p.split(':'))) for p in os.environ['F_PASSES'].split(',')]
PAD, BOS, EOS, MAX_IN, MAX_OUT = 0, 2, 3, 254, 256


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20  # bytes on macOS


class Engine:
    def __init__(self, model: str, intra: int) -> None:
        import onnxruntime as ort
        import sentencepiece as spm
        t0 = time.perf_counter()
        so = ort.SessionOptions()
        so.intra_op_num_threads = intra
        so.inter_op_num_threads = 1
        prov = ["CPUExecutionProvider"]
        self.enc = ort.InferenceSession(model + "/encoder_model.onnx", so, providers=prov)
        self.dec = ort.InferenceSession(model + "/decoder_model.onnx", so, providers=prov)
        self.sp = spm.SentencePieceProcessor(model_file=model + "/spm.model")
        self.load_ms = (time.perf_counter() - t0) * 1000

    def run(self, en: str, beam: int = 1) -> tuple[str, float]:
        if beam != 1:
            raise ValueError("AnViMt supports greedy decoding only (beam_size=1)")
        t0 = time.perf_counter()
        ids = [BOS] + self.sp.encode(en.strip(), out_type=int)[:MAX_IN] + [EOS]
        inp = np.array([ids], dtype=np.int64)
        mask = np.ones_like(inp)
        hs = self.enc.run(None, {"input_ids": inp, "attention_mask": mask})[0]
        gen = [BOS]
        for _ in range(MAX_OUT):
            logits = self.dec.run(None, {
                "input_ids": np.array([gen], dtype=np.int64),
                "encoder_hidden_states": hs, "encoder_attention_mask": mask})[0]
            nxt = int(np.argmax(logits[0, -1]))
            if nxt == EOS:
                break
            gen.append(nxt)
        out = [t for t in gen[1:] if t not in (BOS, PAD)]
        return self.sp.decode(out), (time.perf_counter() - t0) * 1000


def emit(fh, row: dict) -> None:
    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    fh.flush()


def main(argv: list[str]) -> int:
    mode, model = argv[0], argv[1]
    if mode == "one":
        print(Engine(model, 2).run(argv[2])[0])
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
                    print(f"[anvimt i{intra} b{beam}] {i + 1}/{len(sents)} {ms:.1f} ms", flush=True)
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
