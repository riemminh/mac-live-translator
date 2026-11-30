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

Fresh EnViT5 download/conversion was run with `HF_HOME` and `--model-dir` in an isolated folder using `uv run --locked --group setup python -m mac_live_translator.setup_model`. The pinned Whisper snapshot was downloaded to the same isolated cache using `--with-whisper`. The four EnViT5 digests were byte-identical to the trusted pre-converted copy.

The existing default EnViT5 installation at `~/Library/Application Support/mac-live-translator/models/envit5-ct2-int8` was upgraded offline to the Phase 08 checksum manifest using:

```bash
uv run --locked python -m mac_live_translator.setup_model --from-converted "$HOME/Library/Application Support/mac-live-translator/models/envit5-ct2-int8"
```

All four required SHA-256 checksums verified (`Ready: .../envit5-ct2-int8`), and the previous installation was preserved at `~/Library/Application Support/mac-live-translator/models/envit5-ct2-int8.backup-t737zlf0/model`.

The audio replay processes were run under macOS `sandbox-exec` with the profile `(version 1) (allow default) (deny network*)` and `HF_HUB_OFFLINE=1`. Both used verified local models.

## Hardware runs

M1 Pro (10 cores), 16 GiB, macOS 27.2.1, arm64 Python 3.12.12, AC power. Whisper Small.en MLX and EnViT5 CT2 INT8, one engine load per run, beam 1, intra 2, inter 1. Both use `meeting_01.wav` SHA-256 `7900a378af7008d635556ebac579e77db33199fcaf3aea2449c58c2159294f32`. Hybrid enabled with Persistent off.

```bash
python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --drain-s 4
python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --passes 24 --pass-gap-s 0 --drain-s 4
python -m benchmarks.replay_check benchmarks/out/replay_20261130_165126_a94ffbca.jsonl benchmarks/out/replay_20261130_165212_e4c22361.jsonl
```

Both artifacts completed (`ended=True`, `errors=[]`, `dropped=0`, `worker_drops={"audio": 0, "translation": 0}`) and passed `replay_check` (with unfinished-artifact, `incomplete`/`skipped`, and per-pass final count validation):

| Metric (timing boundary) | Unseen 1-pass (`replay_20261130_165126_a94ffbca.jsonl`) | Repeated-cache 24-pass soak (`replay_20261130_165212_e4c22361.jsonl`) |
|---|---|---|
| Duration / completion | `38.82 s` PCM feed, `43.40 s` total, `1` pass (`ended=True`) | `931.73 s` PCM feed (`15m31.7s`), `936.09 s` total (`15m36.1s`), `24` passes (`ended=True`) |
| Whisper decode (`asr_latency.ms`) | P50 `191.6 ms`, P95 `224.7 ms`, max `371.2 ms` (`n=30`) | P50 `190.3 ms`, P95 `221.7 ms`, max `1255.2 ms` (`n=715`) |
| EnViT5 (`engine_inference.seconds`) | P50 `131.5 ms`, P95 `177.0 ms`, max `201.9 ms` (`n=25`) | P50 `123.1 ms`, P95 `169.4 ms`, max `303.2 ms` (`n=399`) |
| Engine calls by job type | `speculative=16`, `fragment=9` (`total=25`) | `speculative=390`, `fragment=9` (`total=399`) |
| Speech-end (`at`) → First-VI (`first_token_received` / partial) | P50 `-2203.5 ms`, P95 `-1335.6 ms` (`n=8`; speculative emits before speech end) | P50 `-2287.7 ms`, P95 `-1229.1 ms` (`n=192`) |
| Speech-end (`at`) → Final-VI (`final_vi`) | P50 `166.6 ms`, P95 `194.8 ms`, max `203.4 ms` (`n=8`) | P50 `0.7 ms`, P95 `1.6 ms`, max `205.1 ms` (`n=192`) |
| Speech-end (`voiced_end`) → Final-VI (`final_vi`) | P50 `952.4 ms`, P95 `1209.7 ms` (`n=8`, includes VAD hangover) | P50 `1025.0 ms`, P95 `1066.5 ms` (`n=192`, includes VAD hangover) |
| Cache hit rate | `0/33` (`0.0%`) lookups; `0/8` finals (`session_exact`) | `368/798` (`46.1%`) lookups; `184/192` (`95.8%`) finals (`session_exact`, passes 1–23) |
| Peak RSS (**replay process only**, no Qt GUI) | `1086.28 MiB` | `1377.42 MiB` |
| Max backlog (`audio` / `translation`) | `7` / `0` | `50` / `0` |
| Missing / incomplete / cancelled / dropped | `0` / `0` / `0` / `0` (`8/8` EN & VI finals) | `0` / `0` / `0` / `0` (`192/192` EN & VI finals, `8/pass`) |

- **Unseen vs. repeated-cache distinction**: The 1-pass run measures cold-session unseen input (`0%` cache hits, `166.6 ms` P50 `speech_end(at)→final_vi`). The 24-pass run is a repeated-cache stability soak (`95.8%` final cache hits across passes 1–23, `0.7 ms` P50 `speech_end(at)→final_vi`) and does not establish unseen-input latency speedup. Both are single runs (`n=1` workload run).
- **RSS boundary**: Peak RSS above (`1086.28 MiB` and `1377.42 MiB`) is from `benchmarks/run_replay.py` (Whisper + EnViT5 without PySide6/Qt). Actual live PySide6 application RSS is **NOT RUN**.

## Remaining NOT RUN / BLOCKED

- **Live BlackHole 2ch capture & real Teams 1-1 meeting**: **NOT RUN** (requires interactive user audio routing and live call).
- **Live PySide6 application RSS**: **NOT RUN** (only headless replay RSS was measured).
- **Spoken Vietnamese playback (`--speak` / `--test-voice`)**: **BLOCKED** (no Vietnamese system voice installed on this Mac).
- **Native Vietnamese review** of preloaded/template strings: **NOT RUN** (pending user/native review).

## Rollback

Revert the Phase 08 commit(s) on `refactor/hybrid-translator` (`git revert`), or open a worktree at `d2a22e4` and run `uv sync --locked`. Keep `~/Library/Application Support/mac-live-translator/memory.db` and `benchmarks/out/`. To restore the Phase 07 EnViT5 directory, use the preserved backup at `~/Library/Application Support/mac-live-translator/models/envit5-ct2-int8.backup-t737zlf0/model`.
