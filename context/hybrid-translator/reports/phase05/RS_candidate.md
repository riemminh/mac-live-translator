# P05-RS: Candidate research (EN→VI fast model)

Date: 2026-11-30. Branch `refactor/hybrid-translator`. Repo not edited except this file. No benchmark run.

## 1. Task status
DONE. Candidate chosen: **Helsinki-NLP/opus-mt-en-vi** (MarianMT) converted to CTranslate2 INT8 by us. No alternative needed (OPUS-MT is available and works). Weights downloaded (289 MB < 400 MB, Apache-2.0 verified) to `/tmp/p05-models`, converted, and smoke-tested with 6 sentences (not a benchmark).

## 2. Candidate + evidence

| Item | Evidence |
|---|---|
| Repo id | `Helsinki-NLP/opus-mt-en-vi` (HF API) |
| Revision SHA | `989c9fb9ec63987901022baf0182dcec3e149be6` (last modified 2023-08-16) |
| Direction | EN→VI (`eng-vie`, MarianMTModel, transformer-align, 6+6 layers, d_model 512, vocab 53685) |
| License | `apache-2.0` (HF API metadata and README front matter). Permits local use, redistribution, modification. |
| Files (bytes) | pytorch_model.bin 288,866,577; tf_model.h5 289,314,904 (not needed); source.spm 808,612; target.spm 756,198; vocab.json 1,192,392; config.json 1,394; generation_config.json 293; tokenizer_config.json 44; metadata.json 1,103; README.md 2,188 |
| sha256 (downloaded) | pytorch_model.bin `50eec80a5807001b9efdf06e76a2d3a7ed61d798af6bc96539ea7679f7d97a99` (matches HF LFS oid); source.spm `fdd9ab48…37cd`; target.spm `fb8ad63c…0bb5`; vocab.json `fccff4e1…3c7` |
| Tokenizer | SentencePiece source.spm / target.spm (spm32k). Present. |
| Card quality note | Tatoeba-test.eng.vie BLEU 37.2, chr-F 0.542 (2020-06-17 model). Tatoeba is short, simple sentences. No meeting-domain figure. |
| Card note on language token | README says a sentence-initial `>>id<<` token is required (`vie`, `vie_Hani`). See Risks. |
| CT2 INT8 output | `model.bin` 73,683,315 B (sha256 `1d18bc1c…1b26`); whole dir 73 MB; conversion 10.5 s |
| arm64 / py3.12 | CPython 3.12.12, `uname -m` = arm64. `ctranslate2-4.9.1-cp312-cp312-macosx_11_0_arm64.whl` (1,662,991 B, sha256 `33e2d554c63d5500349490e8afca546933ec9fb821e79af084209667d080d579`). `sentencepiece-0.2.3-cp312-cp312-macosx_11_0_arm64.whl`. |
| CT2 compute types on this CPU | `{'int8', 'int8_float32', 'float32'}` (no float16 on CPU) |
| Threads | `Translator(..., inter_threads=1, intra_threads=1/2/4)` all constructed OK |
| Peak RSS (smoke, 1 process, int8, intra 2, includes torch import) | ~235 MB upper bound; real runtime without torch is lower. Must be re-measured in benchmark. |

### Licenses of deps
| Package | Version | License | Needed at |
|---|---|---|---|
| ctranslate2 | 4.9.1 | MIT (PyPI metadata) | runtime |
| sentencepiece | 0.2.3 | Apache-2.0 (upstream project; PyPI field empty, not re-fetched) | runtime |
| transformers | 5.24.1 | Apache-2.0 (PyPI metadata) | conversion only |
| torch | 2.15.0 | BSD-style (not re-fetched). Already in `uv.lock` (via mlx-whisper). | conversion only |
| opus-mt-en-vi weights | rev above | Apache-2.0 | runtime |

Existing `uv.lock` has numpy 2.5.4, huggingface-hub 2.4.0, torch 2.15.0. The scratch resolve picked numpy 2.5.5, huggingface-hub 2.5.0 with the new packages; no conflict seen. Not tested against the full project lock (repo untouched).

## 3. Commands executed (all exit 0 unless noted)
1. `git rev-parse --show-toplevel; git branch --show-current` → `/Users/collins/Documents/mac-live-translator`, `refactor/hybrid-translator` (0)
2. `curl -s "https://huggingface.co/api/models/Helsinki-NLP/opus-mt-en-vi?blobs=true"` (0)
3. `curl -s …/resolve/<rev>/{README.md,metadata.json,config.json,generation_config.json}` without `-L`: returned only "Temporary Redirect" text (exit 0). Re-ran with `-L`: OK.
4. `curl -s "https://huggingface.co/api/models?search=opus-mt-en-vi"` (0): existing third-party CT2 conversions (e.g. `dekthedev/opus-mt-en-vi-ct2-int8`, `gaudi/opus-mt-en-vi-ctranslate2`). Not used: unpinned, unknown provenance.
5. `rm -rf p05-venv` → **DENIED** by user permission rule (no harm; dir did not exist).
6. `uv venv /tmp/p05-venv --python 3.12` (0)
7. `uv pip install --python /tmp/p05-venv/bin/python --dry-run ctranslate2 sentencepiece transformers` (0): ctranslate2==4.9.1, sentencepiece==0.2.3, transformers==5.24.1, tokenizers==0.23.3, numpy==2.5.5.
8. PyPI JSON queries for ctranslate2 4.9.1, sentencepiece 0.2.3, transformers 5.24.1 (0).
9. `uv pip install --python /tmp/p05-venv/bin/python "ctranslate2==4.9.1" "sentencepiece==0.2.3" "transformers==5.24.1" torch` (0). Then `import ctranslate2,torch` (0): 4.9.1, 2.15.0.
10. `curl -sfL -o <file> https://huggingface.co/Helsinki-NLP/opus-mt-en-vi/resolve/989c9fb9…/<file>` for 8 files into `/tmp/p05-models/opus-mt-en-vi-src` (all 0); `shasum -a 256 *` (0).
11. `ct2-transformers-converter --model /tmp/p05-models/opus-mt-en-vi-src --output_dir /tmp/p05-models/opus-mt-en-vi-ct2-int8 --quantization int8 --copy_files source.spm target.spm` (0). Warnings only: `torch_dtype` deprecated; "Recommended: pip install sacremoses" (not needed for CT2 path).
12. `/tmp/p05-models/smoke.py` (0): 6 translations, thread construction 1/2/4.

Smoke outputs (beam 4, intra_threads 2):
- no prefix: "The meeting starts at three PM." → "Cuộc họp bắt đầu lúc 3 giờ chiều." OK
- no prefix: "Can you share your screen?" → "Bạn có thể chia sẻ màn hình của bạn không?" OK, stiff
- no prefix: "We need to review the budget before Friday." → "…ngân sách trước **6 giờ**." **WRONG** (Friday became 6 o'clock)
- `>>vie<<` prefix: same three → "Buổi họp bắt đầu lúc 3 giờ chiều." / "Bạn có thể chia sẻ màn hình không?" / "…xem lại **kế hoạch** trước thứ sáu." (budget→kế hoạch, wrong word; Friday correct)

CT2 4.9.1 also printed a warning that an experimental MPS backend exists. We do not use it (CPU only, as the architecture says do not assume Metal).

## 4. Install / pin plan
Separate install step, run once before meetings. Runtime never downloads.

Runtime deps (to add in the phase that implements the adapter, via uv, with `uv.lock`):
`ctranslate2==4.9.1`, `sentencepiece==0.2.3`. Conversion deps are NOT runtime deps; keep them out of `pyproject.toml`.

Steps (user runs on Mac):
```bash
# 1. runtime deps (when adapter phase approved): add pins to pyproject, then
uv sync --locked
# 2. one-time model prep in a throwaway env (conversion deps only)
uv venv /tmp/p05-venv --python 3.12
uv pip install --python /tmp/p05-venv/bin/python "ctranslate2==4.9.1" "sentencepiece==0.2.3" "transformers==5.24.1" torch
R=989c9fb9ec63987901022baf0182dcec3e149be6
D=~/.cache/mac-live-translator/models/opus-mt-en-vi-src   # path is a proposal
mkdir -p $D && for f in pytorch_model.bin config.json generation_config.json source.spm target.spm vocab.json tokenizer_config.json; do
  curl -fL -o $D/$f https://huggingface.co/Helsinki-NLP/opus-mt-en-vi/resolve/$R/$f; done
echo "50eec80a5807001b9efdf06e76a2d3a7ed61d798af6bc96539ea7679f7d97a99  $D/pytorch_model.bin" | shasum -a 256 -c
/tmp/p05-venv/bin/ct2-transformers-converter --model $D \
  --output_dir ~/.cache/mac-live-translator/models/opus-mt-en-vi-ct2-int8 \
  --quantization int8 --copy_files source.spm target.spm
```
Expected disk: source 289 MB (deletable after convert), INT8 output 73 MB. Expected RAM: tens of MB to ~100 MB model weights plus CT2 buffers; measured ceiling 235 MB RSS including torch import. Real value to be measured in benchmark.

Load/warm: one `ctranslate2.Translator(dir, device="cpu", compute_type="int8", inter_threads=1, intra_threads=N)` created at app start, one warmup translate before capture. Threads to compare: intra_threads 1, 2, 4 (architecture: start at 2). `beam_size` 1 vs 4 is another latency knob. Translate is blocking and non-cancellable once started: discard stale output (per architecture).
Use `device="cpu"`; do not use `mps`.

Tokenization: `source.spm` encode to pieces, append `</s>`, call `translate_batch`, decode with `target.spm`. Needs no transformers at runtime.

## 5. Risks
1. **Quality is the main question.** Card BLEU 37.2 is on Tatoeba, not meetings. Smoke test already shows a wrong number-like substitution (Friday → "6 giờ") without prefix and a wrong word (budget → kế hoạch) with prefix. These are the kind of critical errors the gate must catch.
2. **Language token:** card says `>>vie<<` required; model also produced output without it. Benchmark both, pick one, keep fixed. The prefix changed output in all 3 samples.
3. Model is from 2020 training, small (6 layers), trained on OPUS/Tatoeba-style text. Weak on names, jargon, long sentences, ASR-style text without punctuation.
4. No internal confidence calibration; runtime guard must use number/entity/length checks, not model score.
5. CT2 conversion done by us with transformers 5.24.1 / torch 2.15.0. Works today; keep versions pinned.
6. Non-streaming and non-cancellable: stale results must be dropped.
7. Concurrency with MLX Whisper on the same CPU/GPU memory: not measured.
8. `sentencepiece` and `torch` license text not re-fetched; both are widely known permissive (Apache-2.0, BSD). Low risk.
9. Third-party pre-converted CT2 repos exist but are not pinned or audited; do not use.

## 6. Recommendation: **GO** for benchmarking
Model `Helsinki-NLP/opus-mt-en-vi` @ `989c9fb9ec63987901022baf0182dcec3e149be6`, CT2 4.9.1 INT8, CPU, threads 1/2/4, with and without `>>vie<<`. GO is for measuring only. Adoption depends on the Phase 05 quality gate; the early samples suggest it may fail on numbers/dates and terms. Compare on the held-out set against TranslateGemma 4B, include number/day/time slot checks.

## 7. Blockers
None. Scratch artifacts remain in `/tmp/p05-venv` and `/tmp/p05-models` (converted model ready at `/tmp/p05-models/opus-mt-en-vi-ct2-int8` for the benchmark worker; `/tmp/p05-models/smoke.py` is a throwaway).

Not checked: full-project `uv lock` resolution with ctranslate2/sentencepiece added; CPU/RAM under Whisper load; latency (no benchmark run).
