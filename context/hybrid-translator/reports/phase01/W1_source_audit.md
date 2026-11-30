# W1 Source Audit (Phase 01, read-only)

Repo `/Users/collins/Documents/mac-live-translator`, branch `refactor/hybrid-translator`, HEAD `52ad69b`. Paths below are relative to `mac_live_translator/` unless they start with a root file name.

## 1. Task status

DONE (static audit only). No hardware run, no Ollama/Whisper run, no benchmark, no cloud call. Every claim is from reading code; none was reproduced at runtime.

## 2. Files reviewed

- Read line by line: `config.py`, `events.py`, `pipeline/live.py`, `pipeline/metrics.py`, `asr/{whisper,stability,segmentation}.py`, `translation/{models,scheduler,worker,worker_jobs,speculative,speculative_worker,ollama,reconcile,policy,cues}.py`, `audio/{routing,devices}.py`, `cli/commands.py`, `gui/{window,top_bar,translation_panel,translation_events,subtitle_state,workers,app}.py`, `pyproject.toml`, root wrappers (`ui.py`, `main.py`, `live_pipeline.py`, `meeting_*.py`, `claude_client.py`, `knowledge_store.py`).
- Grep and partial read only (cloud gating, persistence, import graph): `copilot/client.py`, `gui/copilot_actions.py`, `gui/understanding_controller.py`, `gui/memory_dialog.py`, `context_service/{engine,server}.py`, `knowledge/store.py`, `context_service/fts_store.py`.
- NOT read in detail: `copilot/{assistant,compactor,parser,streaming,prompts,compaction_prompt,models}.py`, `context_service/{analyzer,analysis_pipeline,api,session,models,memory_bridge,prompts}.py`, `meeting/*`, `knowledge/{chunker,loader,search,models}.py`, `gui/{theme,vietsub_view,understanding_*,copilot_panel,copilot_panels}.py`, `audio/{tts,monitor}.py`, `cli/legacy_*.py`. `uv.lock` checked only with `uv lock --check`.
- Source is unchanged since the baseline `fcf3310`: `git diff --name-only fcf3310 HEAD` lists only `context/…`, `CODEX_START_HERE.md`, `SPEC.md`, `SPEC_02_REFACTOR_MAX_200_LINES.md` (docs). So the 01_REVIEW baseline matches the current code.

## 3. Flow: Audio -> ASR -> Translation -> UI

1. Capture: `sd.InputStream` BlackHole 2ch, 48 kHz, 2 ch, 20 ms blocks, callback copies into `queue(400)` (`pipeline/live.py:35,44-58,86-93`). Full queue drops the oldest block (`live.py:52-56`).
2. ASR thread (`asr/segmentation.py:28`): mono mix and RMS gate `min_rms=0.004` (`:163-165`, `config.py:19`). A segment opens on the first voiced block (`:166-173`). Partial decode: every >=0.75 s, only on a voiced block, over the last 7 s resampled to 16 kHz (`:53-54,183-185`). Final when pause >=0.55 s (after sentence punctuation) or 0.85 s, with >=1.2 s of audio, or hard cut at 7 s (`:186-189`). Whisper runs synchronously in this same thread (`:55`, `asr/whisper.py:25-36`).
3. Stability: common prefix of two successive hypotheses (`:105-108`, `asr/stability.py:18`). A fragment of 4-8 stable words is queued as a high-priority job (`:122-137`). Otherwise a speculative draft is chosen (`:138-143`, `translation/speculative.py:10`).
4. Translation thread (`translation/worker.py:16`): priority fragment > speculative > reconcile (`:40-56`). Fragments and drafts stream from Ollama `/api/chat` (`translation/ollama.py:66-136`). Reconcile uses non-stream `translate()` (`worker_jobs.py:30`). `maybe_finalize` emits `vietnamese_final` (`translation/reconcile.py:28-76`).
5. Events: pipeline threads call `Window.post` into `queue(512)` (`gui/window.py:44,112-118`). A `QTimer` drains every 50 ms (`:80-82,120-126`) into `handle_translation_event` (`gui/translation_events.py:24`). That updates the labels, history `QTextEdit`s, `SubtitleState` and `MeetingContextStore`.

## 4. Findings and evidence

Severity scale: P0 = wrong or hidden result, or data/privacy risk. P1 = reliability, latency or correctness bug that is likely in normal use. P2 = quality, maintainability or low-probability issue. No P0 on privacy was found (see 4.4). P0 here means user-visible failure that is silent.

### 4.1 P0

- **P0-1 Pipeline errors are invisible and overwritten.** Errors become `status` "Error: …" (`gui/window.py:173-174`), then `finally` posts `stopped` (`:175-176`). The `stopped` handler sets the same label to "Stopped" (`gui/translation_events.py:146`). That label is hidden (`gui/top_bar.py:112-113`). The user sees a stopped app with no reason (Ollama down, device changed, queue full, worker crash). Matches the 01_REVIEW note, and it is worse: the error is never visible at all.
- **P0-2 No UI handler for degradation events.** `translation_skipped` (`segmentation.py:89,152`), `translation_delayed` (`worker_jobs.py:32`, `speculative_worker.py:64`), `health` (`live.py:103`) carry dropped audio and backlog, and no `gui/` code handles them. `grep` of `gui/` finds no consumer. Dropped audio is silent.

### 4.2 P1

- **P1-1 Translation worker busy-spin.** The wait loop exits when `low_jobs` is non-empty (`translation/worker.py:34`), but the reconcile job is only taken when `not active_speaking` (`:54`). Otherwise `valid=False` and `continue` (`:58-62`) loops with no wait. While someone is speaking and a reconcile job is queued, the loop spins on `scheduler.cv`, the same lock the ASR thread uses (`segmentation.py:72,118`). Not measured.
- **P1-2 Stop does not cancel an in-flight fragment stream.** `worker_jobs.py:66` creates a local `cancel` that nothing sets. `:110` passes `cancel if not stop.is_set() else stop`, which is evaluated once at call time, so a later `stop.set()` is ignored. The stream ends only on its own, bounded by `num_predict 160` and the 45 s read timeout (`ollama.py:105,109`). `live.py:112` joins workers for only 1 s, so daemon threads can outlive "stopped". The same applies to stale fragments after `invalidate_from`: the token callback only returns early (`worker_jobs.py:77-78`) and the Ollama request keeps running and blocks the single consumer.
- **P1-3 One non-cancel exception kills the whole session.** `execute_fragment_job` catches only `TranslationCancelled` (`worker_jobs.py:121`). A timeout, HTTP error or the `RuntimeError` at `ollama.py:135` propagates to `guarded` (`live.py:60-67`), which sets `stop`. Combined with P0-1 the user sees nothing. The queue-full path also raises on purpose (`scheduler.py:88-91`, `segmentation.py:87-90`).
- **P1-4 Cross-thread iteration of `recent_final_en`.** `build_context` iterates the deque (`scheduler.py:69`). It is called outside the lock at `segmentation.py:137,143`, while the translation thread appends to the `maxlen=2` deque (`reconcile.py:57`, `live.py:41`). An append that evicts an item during iteration can raise `RuntimeError: deque mutated during iteration`, which kills the ASR thread. Low probability. Not reproduced.
- **P1-5 ASR decode blocks audio draining.** Whisper decode runs in the thread that reads `blocks` (`segmentation.py:55,147`). Capture drops the oldest blocks when 400 are queued (`live.py:52-56`). A sequence gap makes the ASR thread discard the current segment: it clears audio and fragments and emits `translation_skipped` "audio overflow" (`segmentation.py:150-161`). Words are lost, not delayed. A decode over 8 s (cold or loaded machine) would trigger it. Not measured.
- **P1-6 Draft latency recorded as 0.** Speculative payload has no `latency` (`speculative_worker.py:32-40,52-60`). The UI does `data.get("latency", 0.0)` and shows "Nháp: 0.00s" (`translation_events.py:84-86`), and stores 0.0 in `win.results` (`:124,126`). Confirms 01_REVIEW.
- **P1-7 `current_id` is shared by EN and VI, and old VI can win.** `english_partial` ignores older ids (`translation_events.py:27-28`) but `vietnamese_partial` has no such guard and sets `current_id` back (`:71`). A late partial for segment N overwrites the live cue while N+1 is current (`:76-79`).
- **P1-8 Provisional text enters "recent confirmed".** `update_vietnamese` appends every cue except the last to `recent_captions` regardless of `status` (`subtitle_state.py:42-47`). Draft or stable partials of a long sentence become "confirmed" and can duplicate the final text (`:49-52` only compares with the last entry).
- **P1-9 Short answers hidden from live subtitle.** `FILLER_WORDS` contains yes/yeah/okay/right/so/well (`translation/policy.py:45-48`). `is_filler` is true for any 1-3 word utterance made only of them (`:51-55`). The UI then skips live EN/VI updates (`translation_events.py:31,44,75,105`). Confirmations such as "Yes.", "Okay.", "Right." appear only in history tagged "(filler)". They are still translated. "you know" can never match because `is_filler` tests single tokens (`:46,55`). Also excluded from `recent_final_en` (`reconcile.py:56`).
- **P1-10 Stream EOF accepted as success.** If the HTTP stream ends without `done`, `translate_stream` returns the partial text (`ollama.py:112-135`). Only empty or `<think>` output is rejected. Only the `done` chunk gives stats (`:128-131`).

### 4.3 P2

- P2-1 `scheduler.invalidate_from` cancels the speculative job before checking whether the prefix still matches (`scheduler.py:110-113`). Confirms 01_REVIEW. Churn is not measured.
- P2-2 Reconcile `translate()` has no context, no cancel and no timeout shorter than 45 s (`worker_jobs.py:30`, `ollama.py:36-63`). It blocks the single consumer.
- P2-3 New `requests.Session` per request (`ollama.py:43,92`): no connection reuse.
- P2-4 `window.drain` is an unbounded `while True` per 50 ms tick (`window.py:120-126`). `show_history` calls `setPlainText` with up to 150 lines on every final event (`translation_events.py:17,43,51,115,120`).
- P2-5 `Window.post` drops only partial/status events when the queue is full. Any other event, including pure telemetry (`trace`, `ollama_stats`, `coverage_final`), sets `stop_event` (`window.py:112-118`). `event_overflow` is set but never read (grep: only `window.py:45,117,131`). `trace` events are many per segment and have no UI handler.
- P2-6 `latency_pill` is created (`top_bar.py:104`) and never updated (grep). `ai_status_pill` is hard-coded "AI sẵn sàng Claude (Cloud)" (`top_bar.py:96`), even with no key.
- P2-7 Segment hard cut at 7 s without overlap (`segmentation.py:188`) can split words. The window is also the last 7 s only (`:53`).
- P2-8 Unbounded session dicts and sets: `vi_revisions`, `first_english`, `final_en_ids` and others (`window.py:85-92`). Small.
- P2-9 Dead code: `events.py` is never imported (import graph, 4.6). `speech_pipe` parameter is passed through 3 modules and is never given a value (`worker.py:23`, `worker_jobs.py:25,54`, `reconcile.py:34`). `first_vietnamese_received`, `preview_id`, `traces`, `coverage`, `fast_preview_enabled` are set and never used (`window.py:86-92`).
- P2-10 Old worker threads may still run after "stopped" (P1-2), and `Window.start` only checks `self.worker.is_alive()` (`window.py:129`), the outer thread. Overlap of two Whisper/Ollama users after quick restart is possible. Not reproduced.
- P2-11 `config.load_local_env()` runs at import and reads `.env` from CWD and the package dir (`config.py:45-63`). Silent `except Exception: pass`.
- P2-12 `routing.check_route` requires the macOS default output to be a Multi-Output Device in text mode (`audio/routing.py:35-41`). The UI output list excludes Multi-Output/aggregate/BlackHole (`top_bar.py:64-68`, `devices.py:66`), so the "Headphones" combo is a monitor target and the real route comes from the system default. Not checked on a Mac in this audit.

### 4.4 Cloud and privacy check (code only)

- Opt-in checkboxes default to unchecked: `gui/copilot_panel.py:51`, `gui/understanding_panel.py:39`. `ContextEngine.cloud_opt_in = False` (`context_service/engine.py:42`). Requests are gated by `_validate_opt_in` (`gui/copilot_actions.py:100-110`), `engine.trigger_analysis` (`engine.py:96`) and the memory dialog (`gui/memory_dialog.py:110`).
- Only `copilot/client.py:64` creates an `anthropic.Anthropic` client. `stream_chat` callers: `context_service/analyzer.py:83`, `copilot/compactor.py:61`, `copilot/assistant.py:108`.
- The cloud stack is still constructed at window start, before any opt-in (`window.py:48-56`), and `ANTHROPIC_API_KEY` is read from env at `window.py:51` and `client.py:41`. Construction does not send anything.
- `understanding_auto_update` defaults to checked (`understanding_panel.py:44`): after the user opts in, finalized text is sent automatically (`understanding_controller.py:113-118`). This is by design, but it is auto-send after opt-in.
- No disk writes of transcripts found: SQLite uses `:memory:` (`knowledge/store.py:36`, `context_service/fts_store.py:29`). No `write_text`/`open(` in the package except `.env` read (`config.py`).
- Local translation network use: only `http://127.0.0.1:11434` (`config.py:9`, `ollama.py:26,46,97`), `trust_env=False`. `prepare_whisper` uses `local_files_only=True` (`asr/whisper.py:18`).
- `context_service/server.py:15-19` binds only to 127.0.0.1/localhost, but is a standalone entry. Nothing in `gui/` imports it.

### 4.5 Bottlenecks (by reading, unmeasured)

1. Whisper small.en decode every 0.75 s over up to 7 s of audio, serialized with block draining (`segmentation.py:53-55,183`).
2. One translation consumer, one Ollama request at a time. Fragments, drafts and reconcile share it (`worker.py:26-76`). Prompt is rebuilt per request, with context up to 28 words (`scheduler.py:72`).
3. Stale requests are not aborted (P1-2). Speculative drafts are aborted only through `job.cancel_event`.
4. GUI re-renders full history text per event (P2-4).

### 4.6 Dependencies and reusable code

- `pyproject.toml:6-18`: numpy, scipy, sounddevice, soundfile, mlx-whisper, requests, huggingface-hub, PySide6-Essentials, anthropic, fastapi, uvicorn. `requires-python >=3.12,<3.13` (`:3`). `uv lock --check --offline` printed "Resolved 77 packages" (no error shown).
- Used by the local translation path: numpy, scipy (`resample_poly`, `segmentation.py:54`), sounddevice, mlx-whisper, requests, huggingface-hub, PySide6. `soundfile`: not checked (likely TTS only).
- Cloud-only: `anthropic` (`copilot/client.py:11`). `fastapi` and `uvicorn` are used only by `context_service/api.py` and `server.py`, which the GUI does not import.
- Import graph (AST scan, in-memory): modules never imported by another module: `events`, `context_service.server`, and the root wrappers/entry points (`ui`, `main`, `live_pipeline`, `meeting_*`, `claude_client`, `knowledge_store`). No syntax errors. No Python file over 200 lines (max 198: `gui/copilot_panels.py`).
- Reuse as-is (local path): `audio/{devices,routing}.py`, `asr/{whisper,stability}.py`, `translation/{ollama,policy,cues}.py`, `pipeline/{live,metrics}.py`. Reuse with the fixes above: `asr/segmentation.py`, `translation/{scheduler,worker,worker_jobs,reconcile,speculative_worker}.py`, `gui/{window,translation_events,subtitle_state,top_bar}.py`.
- Cloud/non-target scope (candidates for later cleanup phases, not touched): `copilot/`, `context_service/`, `knowledge/`, `meeting/`, and `gui/{copilot_*,understanding_*,memory_dialog,workers}.py`. `cli/legacy_*.py` and `audio/tts.py` back the CLI `--speak` path (`cli/commands.py:12-13,80-89`). Keep until the CLI scope decision (Phase 01 task).

## 5. 01_REVIEW assumptions vs real code

| 01_REVIEW claim | Verdict | Evidence |
|---|---|---|
| Capture 20 ms, queue 400 blocks (~8 s), warm before capture, two workers | Confirmed | `live.py:35,91,29-31,69-80` |
| Whisper window up to 7 s, interval 0.75 s, silence 0.55/0.85 s | Confirmed | `segmentation.py:53,183,187-188` |
| Stable prefix from 2 hypotheses | Confirmed | `segmentation.py:105-108` |
| `invalidate_from` cancels speculative even if prefix valid | Confirmed | `scheduler.py:110` (before the check at `:111-113`) |
| Worker: reconcile only when not speaking; low job may busy-spin | Confirmed | `worker.py:34,54,58-62` |
| Fragment cancel event not linked to stop | Confirmed, worse | `worker_jobs.py:66,110`: stop set after request start is ignored |
| Reconcile calls sync `translate` | Confirmed | `worker_jobs.py:30` |
| Ollama: loopback, stream, 45 s read, keep_alive 10m, Session per request, basic check | Confirmed | `ollama.py:12,104-109,92,134` |
| Draft payload has no `latency`, UI may write 0 | Confirmed | `speculative_worker.py:32-40`, `translation_events.py:84` |
| Reconcile has a finalize branch when fragments are done | Confirmed, 3+ call sites | `segmentation.py:102`, `worker_jobs.py:33,42,166`. All guarded by `seg.finished` under lock (`reconcile.py:38-45`) |
| FILLER_WORDS hides short answers | Confirmed, with detail | Hidden from live cue only. Still translated and kept in history tagged "(filler)" (`translation_events.py:40,112`). "you know" never matches (`policy.py:46,55`) |
| Window 1260x820, min 960x640, splitter 55/45, drain 50 ms, cloud composed at init | Confirmed | `window.py:39-40,73-75,82,48-56` |
| Default page is Understanding | Confirmed | `translation_panel.py:59-63,52` |
| `current_id` shared, final may overwrite, setPlainText whole history, error overwritten by stopped | Confirmed, error case worse (P0-1) | `translation_events.py:29,71,17,146` |
| Cues 75 chars, partial prefix in recent confirmed, EN last 16 words | Confirmed | `subtitle_state.py:35,44-47,60` |
| top_bar: 2 combos, hidden status, latency pill not updated | Confirmed | `top_bar.py:44,55,113,104` (+ grep) |
| Multi-Output needed for GUI text mode, CLI keeps TTS | Confirmed (static) | `routing.py:35-41`, `cli/commands.py:12,61,80` |
| "Priority in scheduler" (`translation/scheduler.py` row) | Imprecise | Priority order is decided in `worker.py:40-56`. The scheduler only holds the queues |

Other discrepancies (docs vs code vs repo):

- `00_START_HERE.md` baseline is `fcf3310`. Local HEAD is `52ad69b`. Python/config files are identical (diff only in docs).
- `AGENTS.md` says `main.py` has "shared audio/model helpers" and `ui.py` is the app. `main.py` is an 8-line wrapper calling `cli.commands.main` (`main.py:1-8`), and `ui.py` calls `gui.app.main` (`ui.py:1-8`).
- `AGENTS.md` cites `SPEC_02_REFACTOR_MAX_200_LINES.md`. That file was deleted in the `fcf3310..HEAD` diff (listed as changed, absent from the work tree root).
- `AGENTS.md` and `config.py:12` use model id `claude-haiku-5-5`. Not verified against Anthropic (no cloud call allowed). 01_REVIEW says Claude is not needed in the target.
- `AGENTS.md` and `00_START_HERE.md` disagree on cloud scope (Copilot kept vs removed). Phase 08 is meant to resolve it.
- `01_REVIEW.md` header says it is "not an audit of every line"; this audit also did not read every file (section 2).

## 6. Commands executed

- `git log --oneline -3`, `git status --short`, `git branch --show-current`
- `git diff --stat fcf3310 HEAD`, `git diff --name-only fcf3310 HEAD`, `git diff --stat fcf3310 HEAD -- '*.py' pyproject.toml uv.lock` (empty)
- `git diff --check` (exit 0)
- `uv lock --check --offline` (printed "Using CPython 3.12.12" and "Resolved 77 packages")
- `wc -l`, `cat -n`, `sed -n`, `grep` over the sources
- An in-memory `python3` AST script (system Python 3.15.2, arm64): syntax parse of all `.py`, line count >200, import graph
- `mkdir -p context/hybrid-translator/reports/phase01`

## 7. Actual test results

- `git diff --check`: clean.
- AST parse of all `.py` files: no syntax error; no file over 200 lines.
- `uv lock --check --offline`: resolved without error output.
- NOT RUN: `uv sync --locked`, `uv run --locked python -m compileall -q .` (writes `__pycache__`), `uv run --locked python main.py --list-devices`, app launch, Whisper/Ollama/BlackHole checks, any benchmark. No tests exist in the repo (`ls`: no tests dir). Hardware routing, installed model list, RAM and OS version are not recorded here.

## 8. Blockers

- No blocker for this audit. Runtime claims (P1-1, P1-2, P1-4, P1-5, P2-10) need a Mac run with BlackHole, Ollama and the Whisper model to confirm. Phase 01 baseline status for those is BLOCKED-HARDWARE until run.

## 9. Recommendations

1. Add a regression case list from section 4 (P0-1, P1-1..P1-9) for Phase 01 baseline and later fixes. Do not fix before measuring (Phase 01 rule).
2. Before Phase 02 memory work, fix lifecycle first: one cancel token tied to `stop`, session and revision (P1-2, P1-3), a worker wait on a runnable-job predicate (P1-1), and take the `recent_final_en` snapshot under the lock (P1-4). Otherwise a cache can store stale or partial results.
3. Make errors visible (P0-1, P0-2): show `status` errors, do not let `stopped` overwrite them, surface `dropped` and `translation_skipped`.
4. Give draft payloads a monotonic `latency` or mark it missing (P1-6). Gate `vietnamese_partial` by segment id (P1-7). Only promote `final` cues to "recent confirmed" (P1-8).
5. Decide the filler policy so a lone "Yes."/"Okay." shows ("No" is not in the filler set) (P1-9).
6. For Phase 08: drop `anthropic`, `fastapi`, `uvicorn` and the cloud composition only after the replacement passes. `events.py`, `speech_pipe` and unused window fields are safe deletions then.
7. Keep `cli/legacy_*` and `audio/tts.py` until the CLI scope decision is recorded.

Skipped or not checked: unread modules listed in section 2 and `soundfile` usage; all runtime claims are unverified on hardware. Risk: line numbers are valid only for HEAD `52ad69b`.
