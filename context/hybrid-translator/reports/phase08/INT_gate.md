# Phase 08 integration gate

Baseline reviewed at `d2a22e4`. Feature branch `refactor/hybrid-translator`, November 30, 2026. [Architecture and cleanup inventory](ARCHITECTURE_CLEANUP.md) and [setup, recovery and rollback](../../../../README.md).

## Implemented

- Persistent edit, delete, clear and import fence outstanding model commits before queuing SQLite work and again on completion. Existing queued writes are ordered ahead of the edit in the FIFO. Successful edits and imports update the durable index and invalidate same-key Session shadows. Imports retain existing verified rows. Opt-out fences queued writes and purges the durable index. Physical deletion closes the writer while retaining Session RAM.
- EnViT5 setup verifies pinned SHA-256 digests for model weights, SentencePiece, shared vocabulary and CT2 configuration. Runtime also checks the pinned Whisper configuration and weights. The installer verifies a staged copy before replacing an existing install and retains a backup. Both downloads were exercised in an isolated cache.
- Debug records a real ASR P50/P95 distribution and sample count. Replay retains raw ASR, CT2, speech-end and health events incrementally.
- Removed the unreachable cloud/Copilot, knowledge and meeting-context paths, obsolete adapters and network benchmark client. Updated the lockfile and consolidated Kiro rules into `AGENTS.md`. Historical fixtures, raw output and report readers were preserved.

## Integration checks

| Check | Result |
|---|---|
| Lock and clean dependency installation | `uv lock --offline` and `UV_PROJECT_ENVIRONMENT=<temp>/venv uv sync --locked --offline` passed. Clean CPython 3.12.12 environment installed 42 distributions. Cloud/REST packages removed. `requests` is still a transitive dependency of Hugging Face and tokenizer libraries. |
| Compile | `python -m compileall -q mac_live_translator benchmarks tests ui.py main.py live_pipeline.py` passed using the clean interpreter. |
| Full unit suite | **833 passed** in 17.50 s in the clean environment. Initial collection detected a test importing the retired translation shim. The import was switched to EnViT5 before the single executed full suite. |
| Memory | Regression tests used temporary SQLite files to verify edit/delete under a held write lock, preservation of an unrelated queued approval, stale generation rejection, import precedence, opt-out, physical deletion, and restart/reload. |
| UI import/privacy | `QT_QPA_PLATFORM=offscreen python -m benchmarks.ui_imports_check` passed with zero forbidden imports, socket connects and data files. The default Cocoa plugin lacked screen access in the restricted command environment. Native verification ran separately. |
| macOS UI smoke | **31 passed**, zero failed, Cocoa with Qt/PySide6 6.12.0. Replayed recorded events into Focus, Mini, History, Memory and Debug. Debug received all 30 Whisper decode samples and displayed P50/P95. Screenshots at `/tmp/mac-translator-phase08-smoke`. |
| CLI diagnostics | Offline `main.py --list-devices` and `--list-voices` passed. BlackHole and Multi-Output were enumerated. The Mac had no installed Vietnamese voice, so spoken playback is **BLOCKED**. |
| Source limits | `git diff --check` passed. No handwritten Python file exceeds 200 physical lines. |

### Fresh setup and offline operation

Fresh EnViT5 download/conversion was run with `HF_HOME` and `--model-dir` in an isolated folder using `uv run --locked --group setup python -m mac_live_translator.setup_model`. The pinned Whisper snapshot was downloaded to the same isolated cache using `--with-whisper`. The four EnViT5 digests were byte-identical to the trusted pre-converted copy. The existing default model installation was left in place. For the Phase 07 manifest, use the offline recovery command in README or rerun setup online.

The audio replay processes were run under macOS `sandbox-exec` with the profile `(version 1) (allow default) (deny network*)` and `HF_HUB_OFFLINE=1`. Both used verified local models. The replay used a separate offline-recovered EnViT5 copy and the existing pinned Whisper cache.

## Hardware runs

M1 Pro (10 cores), 16 GiB, macOS 27.2.1, arm64 Python 3.12.12, AC power. Whisper Small.en MLX and EnViT5 CT2 INT8, one engine load per run, beam 1, intra 2, inter 1. Both use `meeting_01.wav` SHA-256 `7900a378af7008d635556ebac579e77db33199fcaf3aea2449c58c2159294f32`. Hybrid enabled with Persistent off.

```bash
python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --drain-s 4
python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --passes 24 --pass-gap-s 0 --drain-s 4
```

The fixture is about 35 seconds before appended silence. Short run delivers 38.84 s of PCM. The stability run repeats the fixture for about 15m32s. Each is one workload run. The soak includes repeated cache hits and concurrent development checks. It supports a stability check without establishing a latency comparison against prior phases.

- Short raw artifact `benchmarks/out/replay_20261130_165126_a94ffbca.jsonl`
- Stability raw artifact `benchmarks/out/replay_20261130_165212_e4c22361.jsonl`
