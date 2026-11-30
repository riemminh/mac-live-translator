# W4 Verification (Phase 01, read-only review)

Repo `/Users/collins/Documents/mac-live-translator`, branch `refactor/hybrid-translator`, HEAD `52ad69b`. Source paths relative to `mac_live_translator/`. I wrote none of W1-W3. I ran no inference and no benchmark.

## 1. Task status

DONE. (a) 40 claims spot-checked, 0 wrong, 3 imprecise. (b) W2 metrics recomputed and match. (c) Working tree clean for production. (d) Gate walked below. (e) Verdict: **BLOCKED** (recommended), see section 7.

## 2. Files reviewed

`AGENTS.md`, `phases/01_AUDIT_BASELINE.md`, `05_BENCHMARK.md`, `07_PROGRESS.md` (header only), `reports/phase01/W1_source_audit.md`, `W2_perf_baseline.md`, `W3_ui_arch_audit.md`, `benchmarks/{common,run_text,report}.py`, `benchmarks/fixtures/text_en.json`, `benchmarks/out/text_20261130_111223.jsonl`, `benchmarks/out/.gitignore`, `.gitignore`, and the source lines cited below.

## 3. Findings + evidence

### 3a. W1/W3 claims vs source (confirmed / wrong)

| # | Claim | Source check | Verdict |
|---|---|---|---|
| 1 | W1 P0-1 error then `stopped`, label hidden | `gui/window.py:174` posts `Error:`, `:176` posts `stopped`; `translation_events.py:146` sets "Stopped"; `top_bar.py:112-113` label `setVisible(False)` | Confirmed (W1 said 173-174/175-176, off by 1) |
| 2 | W1 P0-2 no GUI handler for `translation_skipped/delayed/health` | grep: emitted at `segmentation.py:89,152`, `scheduler.py:90`, `worker_jobs.py:32`, `speculative_worker.py:64`, `live.py:103`; zero hits in `gui/` | Confirmed. Note `scheduler.py:90` is a third emit site not listed |
| 3 | P1-1 busy-spin | `worker.py:34` wait exits if `low_jobs`; `:54` reconcile needs `not active_speaking`; `:58-62` `valid=False`, `continue` | Confirmed (static) |
| 4 | P1-2 fragment cancel never set | `worker_jobs.py:66` local `Event()`; `:110` `cancel if not stop.is_set() else stop` evaluated once | Confirmed. `live.py:112` join timeout 1 s also confirmed |
| 5 | P1-3 only `TranslationCancelled` caught | `worker_jobs.py:121`; `live.py:60-67` `guarded` sets `stop` | Confirmed |
| 6 | P1-4 deque iterated outside lock | `scheduler.py:69` iterates; callers `segmentation.py:137,143`; append `reconcile.py:57`; `live.py:41` `deque(maxlen=2)` | Confirmed (static; not reproduced) |
| 7 | P1-5 gap discards segment | `segmentation.py:150-161`; `live.py:52-56` drop oldest | Confirmed |
| 8 | P1-6 draft latency 0 | `speculative_worker.py:32-40` no `latency`; `translation_events.py:84,91` `.get("latency", 0.0)` | Confirmed |
| 9 | P1-7 VI partial no older-id guard | `translation_events.py:68-71`: guard is per-id revision only; `:71` sets `current_id`; English guard `:27-28` | Confirmed |
| 10 | P1-8 non-final cues enter recent | `subtitle_state.py:43-47` regardless of status | Confirmed |
| 11 | P1-9 filler hides short answers | `policy.py:45-55` (yes/okay/right/so/well in set; max 3 words) | Confirmed. UI skip via `translation_events.py:31,75` |
| 12 | P1-10 EOF accepted | `ollama.py:112-131` break on `done`; `:133-136` rejects only empty/`<think>`/>1000 chars | Confirmed |
| 13 | P2-5 any non-partial event overflow stops session | `window.py:112-118`, `event_overflow` read nowhere (`window.py:45,117,131` only) | Confirmed |
| 14 | P2-4 unbounded drain | `window.py:120-126` `while True` | Confirmed |
| 15 | P2-6 `latency_pill` never updated; AI pill hard-coded | `top_bar.py:104` only; `:96` text | Confirmed |
| 16 | P2-9 `events.py` unused | grep `import events` in project `.py`: no hits outside `.venv` | Confirmed |
| 17 | W1 4.6 no file over 200 lines (max 198) | `wc -l`: `copilot_panels.py` 198, `window.py` 195, `segmentation.py` 194 | Confirmed |
| 18 | W1 4.4 cloud stack built at init, key read from env | `window.py:48-56`, `:51` | Confirmed |
| 19 | W1 5 `invalidate_from` cancels before prefix check | `scheduler.py:110` then `:111-113` | Confirmed |
| 20 | W1 5 capture/seg timings | `segmentation.py:53,183,187-188` not re-read in full | Not checked |
| 21 | W3 U1 window 1260x820, min 960x640 | `window.py:39-40` | Confirmed |
| 22 | U3/U4 default Understanding, 2-page stack | `translation_panel.py:50-64` | Confirmed |
| 23 | U5 pin uses `setWindowFlag` | `window.py:109`, `top_bar.py:87-89` | Confirmed |
| 24 | U6 VI 16px, EN 12px | `vietsub_view.py:56,63` | Confirmed |
| 25 | U8 status hidden/overwritten | same as #1 | Confirmed |
| 26 | U12 shared `current_id` | `translation_events.py:29,71` | Confirmed |
| 27 | U14 "Hàng đợi: 0" hard-coded | `vietsub_view.py:100` | Confirmed |
| 28 | U15 index-based device combos | `top_bar.py:61-68` (`addItem(..., i)`) | Confirmed |
| 29 | U16 silent start return | `window.py:129-130` | Confirmed |
| 30 | U18 cloud objects in `Window.__init__` | `window.py:48-58` | Confirmed |
| 31 | U19 121 `setStyleSheet` in `gui/` | `grep -c` sum = 121 | Confirmed |
| 32 | U20 line counts window 195, copilot_panels 198, theme 183, translation_events 146 | `wc -l` | Confirmed |
| 33 | U13 | same as #10 | Confirmed |
| 34 | W3 3C `events.py` no importer | see #16 | Confirmed |
| 35 | W3 3B `scheduler.py` `context` 28 words | `scheduler.py:72` `parts[-28:]` | Confirmed |
| 36 | W3 U17 queue overflow stops session | `window.py:112-118` | Confirmed |
| 37 | W3 AGENTS.md cites missing SPEC_02 | `ls` root: no `SPEC*`, `CODEX*` | Confirmed |
| 38 | W3 3C `anthropic/fastapi/uvicorn` in `pyproject.toml:14-16` | `pyproject.toml:14,15,16` | Confirmed |
| 39 | W1 5 "scheduler row priority imprecise" | priority in `worker.py:40-56` | Confirmed |
| 40 | W3 U7 status pill strings | `translation_events.py:81,88,110` partially viewed (82,88-89) | Confirmed (partial) |

Imprecise (not wrong): #1 line offsets by 1; #2 misses `scheduler.py:90`; W3 3B says `AGENTS.md` and `00_START_HERE.md` disagree on unit tests (true, not re-read).

Both reports state they ran nothing. Runtime claims (P1-1, P1-2, P1-4, P1-5, P2-10) stay static; W1 marks them BLOCKED-HARDWARE. Fair.

### 3b. W2 metrics

Recomputed from `benchmarks/out/text_20261130_111223.jsonl` with my own interpolated percentile (same method as `common.percentile`):

| Phase | n | failed | First token P50/P95 | Total P50/P95 | W2 report |
|---|---:|---:|---|---|---|
| cold_first | 1 | 0 | 3696 / 3696 ms | 3854 / 3854 ms | matches (3696, 3854; P95 shown n/a) |
| warm | 57 | 0 | 320 / 391 ms | 467 / 1001 ms | matches exactly |

- File has 61 rows: 1 meta, 1 `mem_before_cold`, 1 cold, 57 warm, 1 `mem_after`. 19 sentences x 3 = 57.
- Fixture sha256 `a0d7c38c...ceebf` equals `shasum -a 256 benchmarks/fixtures/text_en.json` and the meta row.
- Not simulated: each row has Ollama `total_duration`, `eval_count`, `load_duration` (cold load 3.34 s). Ollama `total_duration` matches the wall `total_s` within ~1 ms (e.g. 229 vs 230). Hand check, no fabrication sign. No mock, no `random`, no hard-coded numbers in `benchmarks/*.py`.
- Runner: single thread, sequential, `translate_stream` against `OLLAMA_URL` loopback only (`run_text.py:29-33`, `common.py:49`). `trust_env=False`. No concurrent inference. No cloud URL. Failures are recorded `ok=False`, never 0 (`run_text.py:56-58`). `percentile` returns `None` for empty (`common.py:33-35`). Complies with 05_BENCHMARK "never replace missing with zero".
- NOT RUN is stated honestly in W2 section 1 and 6: Whisper, replay, 15 min, hybrid tiers, RSS/CPU/GPU. `run_replay.py` is not written and says so.
- Limits W2 disclosed: n=1 cold, battery power, no process RSS. I add: P95 for n=57 is the 2nd-3rd largest value, weak. The "cold varies 3.7 s vs 5.3 s" claim depends on run 1, whose file was deleted, so it cannot be re-checked.
- Deleted file: W2 says it removed one self-made file in ignored `benchmarks/out/`. `git ls-files --deleted` is empty, 110 tracked files, none missing. The ignored dir now holds only `.gitignore` and the one jsonl. I cannot prove from git what ignored files existed before; no evidence of any other deletion. Only one jsonl exists, consistent with the claim.
- Process check: no `ollama` or `benchmarks` process running now (`pgrep` empty).
- Issues found in the runner: `ollama_rss_mb` is a misnomer (it is `/api/ps` size, not RSS). The doc string says so. `run_text.py` docstring says run `python benchmarks/run_text.py` but the file uses `from benchmarks.common`, so that form fails; the `-m` form in the report works. Minor.
- Scope fit: 05_BENCHMARK lists `run_text.py`, `run_replay.py`, `report.py`. Two of three exist. Metric gaps vs matrix are labelled NOT RUN.

### 3c. Repo state

- `git status --short`: `?? benchmarks/`, `?? context/hybrid-translator/reports/`. Nothing else. (Before my report W4 file existed; reports dir already untracked.)
- `git diff --stat`: empty. `git diff --name-only`: empty. `git ls-files --deleted`: empty. No production file changed or deleted.
- New files: `benchmarks/{__init__,common,report,run_text}.py`, `benchmarks/fixtures/text_en.json`, `benchmarks/out/.gitignore`, reports. `benchmarks/out/*.jsonl` and `__pycache__` are git-ignored (`!! ` in `--ignored`).
- No cloud call added: `benchmarks/*.py` use `requests` only toward `OLLAMA_URL`/`127.0.0.1:11434`. Grep for `anthropic`/`http` outside those: none.
- Each benchmark file is under 200 lines (79/98/42).
- `uv.lock`, `pyproject.toml` unchanged.
- Note: the jsonl holds sentence text. It is ignored by git; no personal audio. Fixture is synthetic.

## 4. Commands executed

```
git status --short ; git diff --stat ; git diff --check ; git diff --name-only ; git ls-files --deleted ; git status --short --ignored
git log --oneline | head -3
uv run --locked python -m compileall -q .
uv run --locked python -m compileall -q mac_live_translator benchmarks ui.py main.py live_pipeline.py claude_client.py knowledge_store.py meeting_assistant.py meeting_context.py
python3 (inline) recompute n/P50/P95 from the jsonl ; shasum -a 256 benchmarks/fixtures/text_en.json
grep / sed / wc -l / ls / pgrep over sources and benchmarks
```

## 5. Actual test results

| Check | Result |
|---|---|
| `git diff --check` | exit 0, no output |
| `git diff --stat` | empty |
| `uv run --locked python -m compileall -q .` | **exit 1**. Only error: `.venv/.../PySide6/scripts/deploy_lib/android/recipes/PySide6/__init__.tmpl.py` (a third-party Jinja template in `.venv`). 1 error total, none in project code. The AGENTS.md command fails whenever `.venv` has this file; W2 did not hit it because it compiled only `benchmarks`. |
| compileall on project dirs and root files | exit 0 |
| W2 metrics recompute | match |
| Fixture hash | match |

Not run by me: app, `uv sync --locked`, `main.py --list-devices`, benchmark, any model. `compileall` wrote ignored `__pycache__` only.

## 6. Gate checklist (`phases/01_AUDIT_BASELINE.md`)

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Audit tree/imports and source, P0/P1/P2 with file:line | **PASS** | W1 (2 P0, 10 P1, 12 P2) + W3 (20 UI gaps, deletion map); 40 claims checked, 0 wrong |
| 2 | Baseline reproducible command + config + raw metrics or BLOCKED-HARDWARE | **PARTIAL: text baseline PASS, audio baseline BLOCKED-HARDWARE** | Text: command, fixture sha, env, raw jsonl, recomputed. Audio replay, Whisper, 15-min: no runner, no fixture |
| 3 | Existing app run/CLI smoke on Mac or NOT RUN stated | **NOT RUN (stated)** | W1 section 7 and W2 section 6 say so. `uv sync --locked`, `--list-devices`, routing check never run by anyone. Needs the user's Mac session |
| 4 | New runner unit tests / compileall / diff check pass | **PARTIAL** | compileall on project: pass. `compileall .` per AGENTS.md: exit 1 from `.venv` template (not project). diff check: pass. Unit tests: none written. AGENTS.md says no unit tests unless asked; the gate text says "unit tests". The conflict is unresolved. |
| 5 | No change to working translation behavior | **PASS** | `git diff` empty, no tracked file changed |
| 6 | Update progress; stop for review | **FAIL / PENDING** | `07_PROGRESS.md` has no Phase 01 entry yet (grep). Synthesis worker not run. Stop-for-review is satisfied by this report plus a user decision |
| + | Task: record arm64/Python/OS/RAM/models | PASS | in W2 section 4, `meta` row |
| + | Task: confirm physical output vs Multi-Output routing | NOT RUN | W1 P2-12 is static only |
| + | Task: legacy CLI scope; cloud removal target | PASS (static) | W3 3C: default keep CLI; deletion order given |
| + | Phase constraint: no cloud call, no production refactor | PASS | see 3c |

## 7. Blockers

1. Hardware items nobody ran: `uv sync --locked`, `uv run --locked python main.py --list-devices`, app launch, audio routing check, Whisper timing, audio replay, 15-min run. These need the user at the Mac with BlackHole.
2. No audio fixture with usage rights; `run_replay.py` missing.
3. `compileall .` exit 1 caused by `.venv` file, not by the project.
4. `07_PROGRESS.md` not updated.

## 8. Recommendations

**Recommended verdict: BLOCKED-HARDWARE (do not mark PASSED).** The audit and the text baseline are valid and meet their bars. Gate items 2 (audio part), 3 and 6 are not met, and 05_BENCHMARK forbids PASS without the tests. The user may accept the limits and move to Phase 02 explicitly (per `07_PROGRESS.md` line 16: continue only after the limit is recorded and the user accepts). Phase 02 must not start without that approval.

Required fixes by worker:
- **W1:** none required. Optional: correct line offsets for P0-1 (`window.py:174,176`) and add `scheduler.py:90` to P0-2 sites.
- **W2:** (1) change docstring in `run_text.py:4` to `python -m benchmarks.run_text`; (2) rename `ollama_rss_mb` or keep the doc note; (3) mark the "cold 5.3 s" run-1 number as unverifiable (raw deleted); (4) re-run on AC power with 5+ cold runs before using it as the gate baseline; (5) write `run_replay.py` once an audio fixture is chosen.
- **W3:** none required.
- **Synthesis worker:** write the Phase 01 entry in `07_PROGRESS.md` with status BLOCKED-HARDWARE and the list above. Do not write PASS.
- **User:** run on the Mac: `uv sync --locked`, `uv run --locked python main.py --list-devices`, and record output; supply or approve an audio fixture; decide how to read the `compileall .` gate (use project dirs, or exclude `.venv`: `uv run --locked python -m compileall -q mac_live_translator benchmarks *.py`); decide if gate item 4 "unit tests" overrides AGENTS.md "no tests unless requested".

Skipped/not checked: W1/W3 claims on files they themselves did not read; `segmentation.py:53,183,187-188` timings; the deleted run-1 file; runtime behavior. Risk: line numbers valid only at HEAD `52ad69b`.
