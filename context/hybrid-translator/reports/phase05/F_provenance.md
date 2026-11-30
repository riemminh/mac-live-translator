# P6F-R: provenance and setup (envit5 CT2 INT8, AnViMt ONNX)

Setup and smoke only. No timing runs. Timings below are 2-sentence smoke values, NOT measurements.
Date 2026-11-30, Mac arm64, uv 0.9.27, Python 3.12.12 envs. Project `.venv` untouched.

## Provenance (Hugging Face API, read live)

| | VietAI/envit5-translation | Phitran21/AnViMt |
|---|---|---|
| Repo exists | yes | yes |
| Revision | `840bc88104d5a4277af740eaedb024df8c3093e7` (2022-11-21) | `5d2d52800f74df1eebde768f9e800a8030f66873` (2026-09-07) |
| Author | VietAI | Phitran21 |
| Model license | OpenRAIL (`openrail`), use restrictions apply | **CC-BY-NC-4.0, non-commercial** |
| Direction | Both. `en: ` source tag gives VI, `vi: ` gives EN. EN->VI verified by card example and smoke | EN->VI only (card). Verified by smoke |
| Input format | prefix `en: <text>` (verified, card + reference repo). Output can echo `vi: `, strip it | no prefix. `[2]+spm ids+[3]` |
| Arch | T5, ~275M params (reference README) | BART 6+6, d512, ~60.8M, trained from scratch (card) |
| Training data | MTet, PhoMT | PhoMT, TED, TECH, 27k conversation/tech (card) |
| Hub size | pytorch_model.bin 1.10 GB (also tf, flax) | encoder 141.8 MB + decoder 232.9 MB (+ 347 MB zip) |
| Ready ONNX/CT2? | no, converted here | ONNX published, used as is |
| Decode | beam supported (CT2) | greedy only. `decoder_with_past_model.onnx` is NOT in the repo (card mentions it) |

Libraries: ctranslate2 4.9.1 MIT; onnxruntime 1.32.0 MIT; sentencepiece 0.2.3 Apache-2.0; transformers 4.57.6 Apache-2.0 (convert only).

Reference repo nguyentuansi/nemotron-asr-realtime-translate (MIT, HEAD 5935a2e): runs envit5 via CT2 int8 with `"en: "+text`, `ct2-transformers-converter ... --quantization int8`, strips echoed `vi:`/`en:`. It notes the slow T5 tokenizer fails on new transformers.

Flag for user: AnViMt CC-BY-NC bars commercial use. Fine for private testing only.

## Wheels (macOS arm64, cp312)

- ctranslate2 4.9.1: PyPI wheel `ctranslate2-4.9.1-cp312-cp312-macosx_11_0_arm64.whl`. Imports OK.
- onnxruntime 1.32.0: installed on cp312 arm64. Providers: CoreML, Azure, CPU. Used CPU.
- transformers 5.24.1: **converter fails** (`TypeError: 'dict' object is not an instance of 'Sequence' while processing 'vocab'`, T5 tokenizer). Fixed with `transformers<5` (4.57.6). Runtime does not need transformers.

## Commands run and results

```
uv venv --python 3.12 /tmp/f_envit5 && uv pip install -p /tmp/f_envit5/bin/python ctranslate2 transformers sentencepiece torch huggingface_hub
uv venv --python 3.12 /tmp/f_anvimt && uv pip install -p /tmp/f_anvimt/bin/python onnxruntime sentencepiece numpy huggingface_hub
# 1st convert with transformers 5.24.1 -> TypeError above (2m28s incl. 1.1 GB download)
uv pip install -p /tmp/f_envit5/bin/python 'transformers<5'
HF_HOME=/tmp/f_hf /tmp/f_envit5/bin/ct2-transformers-converter --model VietAI/envit5-translation \
  --revision 840bc88104d5a4277af740eaedb024df8c3093e7 --output_dir /tmp/f_envit5_ct2 --quantization int8 \
  --copy_files tokenizer.json tokenizer_config.json special_tokens_map.json spiece.model   # OK
HF_HOME=/tmp/f_hf /tmp/f_anvimt/bin/python -c 'snapshot_download("Phitran21/AnViMt", revision="5d2d528...", local_dir="/tmp/f_anvimt_model", allow_patterns=[encoder_model.onnx, decoder_model.onnx, spm.model, README.md, main.py])'
```

Disk: `/tmp/f_envit5_ct2` 269 MB (model.bin 276,586,782 B); `/tmp/f_anvimt_model` 358 MB; envs `/tmp/f_envit5` 807 MB, `/tmp/f_anvimt` 129 MB; HF cache `/tmp/f_hf` 2.1 GB (deletable).

ONNX I/O (real): encoder `input_ids, attention_mask -> last_hidden_state [b,s,512]`; decoder `encoder_attention_mask, input_ids, encoder_hidden_states -> logits [b,t,32000]`.

## Smoke (invocation = the adapters' `one` mode)

```
/tmp/f_envit5/bin/python benchmarks/f_envit5_worker.py one /tmp/f_envit5_ct2 "<text>" [BEAM]
/tmp/f_anvimt/bin/python benchmarks/f_anvimt_worker.py one /tmp/f_anvimt_model "<text>"
```

| EN | envit5 beam 1 and beam 4 (same) | AnViMt greedy |
|---|---|---|
| The meeting starts at 3 PM on March 12th. | Cuộc họp bắt đầu lúc 3 giờ chiều ngày 12 tháng 3. | Cuộc họp bắt đầu lúc 3 giờ chiều ngày 12 tháng 3. |
| We need to push the changes to the repository and fix the memory leak. | Chúng ta cần đẩy những thay đổi lên kho lưu trữ và sửa lỗi rò rỉ bộ nhớ. | Chúng ta cần phải đẩy các thay đổi lên kho lưu trữ và sửa lỗi rò rỉ bộ nhớ. |

`passes` mode tested on a 2-sentence set: envit5 "We need twelve MB." -> "Chúng ta cần 12 MB."; AnViMt -> "Chúng ta cần 12 MB." and "Please update the API key." -> "Vui lòng cập nhật phím API." (wrong: "phím" = keyboard key; envit5 gave "khoá API"). Smoke latency order of magnitude: envit5 ~100-150 ms, AnViMt ~40 ms. AnViMt peak RSS ~955 MB in that smoke (envit5 ~398 MB). Not measurements.

Beam: envit5 beam_size=1 works. AnViMt beam>1 raises by design (greedy only).

## Adapters

`benchmarks/f_envit5_worker.py` (88 lines), `benchmarks/f_anvimt_worker.py` (105 lines). Same CLI as `ct2_worker.py` (`passes MODEL SET OUT`, `loop MODEL SET OUT STOP INTRA BEAM PREFIX`; PREFIX ignored), plus `one`. Not stdin/stdout, because `ct2_worker.py` is argv/JSONL too. Set file: `{"sentences":[{"id","en"}]}`. AnViMt has no KV cache, so latency grows with length (shortcut noted in its docstring).

## Status

| Candidate | Status | Reasons |
|---|---|---|
| envit5 CT2 INT8 | **GO-TO-MEASURE** | Converted, EN->VI works, beam 1 and 4 work, 269 MB, OpenRAIL. Needs `transformers<5` only at convert time |
| AnViMt ONNX | **GO-TO-MEASURE (non-commercial only)** | Published ONNX works, EN->VI, greedy only. CC-BY-NC license. No KV cache. One visible term error ("phím API") |

Not checked: quality on the 25-sentence set, real latency, Whisper contention, MPS/CoreML paths. Quality review by AI is not a native speaker.
