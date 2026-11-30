# W3 UI & Architecture Audit (Phase 01, read-only)

Repo `/Users/collins/Documents/mac-live-translator`, branch `refactor/hybrid-translator`, HEAD `52ad69b`. Paths are relative to `mac_live_translator/` unless they start with a root file name. All findings come from static reading and grep. Nothing was run.

## 1. Task status

DONE (static audit only). Three parts: (A) UI vs `03_UI_SPEC.md`, (B) target architecture vs code, (C) deletion candidates in `04_CLEANUP.md`. Nothing deleted or edited except this report.

## 2. Files reviewed

- Docs: `AGENTS.md`, `00_START_HERE.md`, `02_ARCHITECTURE.md`, `03_UI_SPEC.md`, `04_CLEANUP.md`, `phases/01_AUDIT_BASELINE.md`, `reports/phase01/W1_source_audit.md` (input only).
- Read in full: `ui.py`, `main.py`, root shims (`live_pipeline.py`, `claude_client.py`, `knowledge_store.py`, `meeting_assistant.py`, `meeting_context.py`), `pyproject.toml`, `gui/{app,window,top_bar,translation_panel,vietsub_view,subtitle_state,translation_events}.py`, `config.py` (lines 1-30).
- Grep only (not read line by line): the rest of `gui/*`, `copilot/`, `context_service/`, `knowledge/`, `meeting/`, `cli/`, `audio/tts.py`, `README.md`, `uv.lock`.
- W1 findings are reused, not re-verified, unless cited below with my own path:line.

## 3. Findings + evidence

### 3A. UI vs `03_UI_SPEC.md` (gaps)

Current window is a 1260x820 two-pane workspace with cloud copilot on the right. The spec asks for a small Focus window.

| # | Spec item | Current | Evidence | Gap |
|---|---|---|---|---|
| U1 | Focus default 680x440, min ~420x250 | 1260x820, min 960x640 | `gui/window.py:39-40` | Large. Min size blocks side-by-side with Teams/Meet. |
| U2 | No Claude/copilot/cards in UI | Right pane is copilot; left pane has Understanding page | `window.py:72`, `translation_panel.py:59-63`, `top_bar.py:96` | Full removal of the right pane, understanding page, Claude badge. |
| U3 | Default = Focus caption | Default page = Understanding (button 0 styled active) | `translation_panel.py:52,59-63` | Must drop stack. |
| U4 | Modes Focus / Mini / History | Only a 2-page stack (Understanding / Vietsub). No Mini, no separate History view | `translation_panel.py:59-64` | Mini and History view absent. |
| U5 | Mini: always-on-top toggle, opacity, drag/resize, no capture restart | Pin exists only as checkbox using `setWindowFlag` + `show()` | `top_bar.py:87-89`, `window.py:108-110` | Pin exists. Opacity, frameless Mini, EN toggle absent. `show()` after flag change may re-show the window; untested. |
| U6 | VI 24-28px, EN 14-15px | VI 16px bold, EN 12px | `vietsub_view.py:56,63` | Fonts too small. No font-size setting. |
| U7 | Provisional/stable/final labels, readable without color | Status pill text exists: "Dự kiến (Draft)", "Ổn định (Stable)", "Hoàn tất (Final)" (with emoji+color) | `translation_events.py:81,88,110` | Mostly met. Pill is set per event, not tied to segment. |
| U8 | Status states idle/loading/listening/stopping/stopped/error; error persists | Status label is hidden. "Error: …" is overwritten by `stopped` | `top_bar.py:112-113`, `window.py:174-176`, `translation_events.py:133,146` | P0 (same as W1 P0-1). No `loading`/`error` state in UI. |
| U9 | Freeze (freezes view only) | Freeze checkbox only toggles Understanding controller | `window.py:104` | No Focus freeze. Re-implement. |
| U10 | Hide EN toggle | None | grep: no such control in `gui/` | Missing. |
| U11 | History: incremental rows, search, copy, EN/VI/Both, jump-to-latest, auto-scroll only near bottom | 3 `QTextEdit`s (VI/EN/Bilingual), newest first (`insert(0,…)`), full `setPlainText` per event, cap 150 lines, no search/copy/jump | `vietsub_view.py:134-142`, `translation_events.py:13-21,41-43,113-115,118-120` | Replace. EN and VI histories are separate lists, not paired rows. |
| U12 | Pair EN to VI by segment+revision, no shared `current_id` | `win.current_id` shared and set by both EN and VI handlers; VI partial has no older-id guard | `translation_events.py:27-29,71` | Confirms W1 P1-7. |
| U13 | Only final promoted to history/"previous" | `update_vietnamese` appends non-last cues of draft/stable text to `recent_captions` | `subtitle_state.py:43-47` | Confirms W1 P1-8. Also `max_recent=2` (`:12`) vs spec "CÂU TRƯỚC" block. |
| U14 | Debug drawer default closed, `—` for missing never 0 | Metrics bar always visible. Draft/final latency uses `.get("latency", 0.0)` and displays `0.00s` | `vietsub_view.py:86-107`, `translation_events.py:84-86,91-93,123-126` | Fake 0 values (W1 P1-6). "Hàng đợi: 0" is hard-coded start text (`vietsub_view.py:100`). `latency_pill` never updated (`top_bar.py:104`). |
| U15 | Settings: routing diagnostics, device identity not stale indices; disable edits during run | Two combos filled once at build, stored by index; BlackHole filter by substring; combos stay enabled during run | `top_bar.py:61-68`, `window.py:129,157-158` | Selection by index (`currentData()`), not name/identity. No routing diagnostics UI. `device_identity` is only used for the output at `window.py:169`. |
| U16 | Start disabled if invalid, visible errors | Start returns silently if no device selected | `window.py:129-130` | No message. |
| U17 | Bounded drain, coalesce drafts, reliable terminal events | `while True` drain with no budget; overflow of non-partial events sets `stop_event` | `window.py:120-126,112-118` | P2-4/P2-5 from W1. A telemetry event can stop the session. |
| U18 | No cloud action/thread from UI | `ClaudeClient`, `ContextEngine`, `MeetingAssistant`, `KnowledgeStore` created in `Window.__init__`; API key read from env | `window.py:48-60,51` | Must be removed from window composition first (Phase 3), packages later (Phase 8). |
| U19 | Neutral high-contrast theme, one QSS | 121 inline `setStyleSheet` calls in `gui/`, plus `theme.py` (183 lines) | `grep -c setStyleSheet` over `gui/` = 121; `theme.py:19` | Styling is scattered. Many colors are hard-coded (e.g. `top_bar.py:28,98`). |
| U20 | Window ≤200 lines/file | `window.py` 195, `copilot_panels.py` 198, `theme.py` 183, `translation_events.py` 146 | `wc -l` | Little room. A Focus composition must be split from the start (session lifecycle apart from layout, per 04_CLEANUP). |

UI parts worth reusing: `SubtitleState` structure (`gui/subtitle_state.py:9-81`) only after fixing U13; event queue + 50 ms `QTimer` (`window.py:44,80-82`); `create_top_bar` device population logic (`top_bar.py:61-68`) as a starting point.

### 3B. Target architecture vs current code (feasibility, risks)

Current local path: `pipeline/live.py` -> `asr/segmentation.py` -> `translation/scheduler.py` -> `worker.py` -> `worker_jobs.py` / `speculative_worker.py` / `reconcile.py` -> `translation/ollama.py` (direct calls). Direct Ollama call sites are taken from W1 (`worker_jobs.py:30,110`, `ollama.py:36-136`); I did not re-read those files.

| Target item (`02_ARCHITECTURE.md`) | Current state | Feasibility | Risk |
|---|---|---|---|
| `TranslationRequest/Result` dataclasses in `translation/models.py` | `models.py` is 58 lines with `Fragment`, `Segment` (`models.py:14,30` carry `context`) | Feasible, fits under 200 lines | Low. Fields `session_id/generation` do not exist yet. |
| Generation fence + no stale emits after Stop/Start | Events have no generation. `stop_event` is replaced per start (`window.py:131`) but old threads may outlive it (W1 P1-2, P2-10). UI uses ids only (`translation_events.py:26-29`) | Needs lifecycle fix first | **High.** Memory commit before this fix can store stale pairs. Order: lifecycle (cancel token, generation) before Phase 2 memory. |
| Cache hit goes through scheduler/UI contract, engine only resolves | Worker jobs call Ollama inline (`worker_jobs.py:30,110`), emit partial/final from the job functions | Feasible if engine is a function called where `translate_stream` is called now | Medium. 3 job types (fragment, speculative, reconcile) each need the hook. Reconcile is non-streaming (W1 P2-2). |
| Exact lookup with context key | `context` string already built per request (`scheduler.py:66-72`) and stored in `Fragment`/job | Feasible. Context is a 28-word rolling string, so exact hits on short replies will be rare unless scoped | Medium. Reading `recent_final_en` is unsafe across threads (W1 P1-4). Fix before it becomes part of a key. |
| Session/persistent/preloaded memory, SQLite opt-in | No memory code on the local path. Existing SQLite is `:memory:` and belongs to cloud copilot packages (W1 4.4) | Feasible as new `translation/memory*.py`. Do not reuse `knowledge/` or `meeting/` | Low. Risk is accidental reuse of FTS stores that are scheduled for deletion. |
| Templates / guards / fuzzy | No code | New code. Pure Python, easy to test | Low-medium. Guard quality is a correctness risk, not a build risk. |
| Fast adapter (CT2) + runtime gate + LLM fallback | Only Ollama exists. `requests` dependency present | Dependency add (e.g. CTranslate2) is not in `pyproject.toml:6-18` | Medium. New dep needs `uv.lock` update and arm64 check. Not feasible to judge without benchmark (Phase 5). |
| Events carry generation/segment/revision/stage; coalesce 50-100 ms | `Window.post` + 50 ms drain exist. `events.py` (32 lines) is never imported (grep `mac_live_translator.events|import events` returned nothing) | Feasible. Could revive or delete `events.py` | Low. |
| One consumer, no starvation, no busy spin | Single consumer in `worker.py:26-76`. Busy-spin P1-1 (`worker.py:34,54,58-62`) | Needs fix | Medium. Quiet CPU burn on M1, skews latency baselines. |
| Do not claim Stop done until capture stopped | `Window.stop` sets event and shows "Stopping…" (`window.py:181-183`); `stopped` is posted by the outer `finally` (`:175-176`) | Partial. Outer thread end is not the same as inner threads end (W1 P2-10) | Medium. |
| ≤200 lines per file | `scheduler.py` 127, `worker_jobs.py` 166, `segmentation.py` 194 | `segmentation.py` has 6 lines left; any hook there forces a split | Medium. Plan the split before editing. |
| Preloaded data "no hidden test answers" | No dataset or fixtures in repo (`ls` shows no tests/fixtures) | Needs data creation | Process risk; belongs to Phase 4/05_BENCHMARK. |

Conflicts and gaps in the docs themselves:
- `AGENTS.md` still states the Claude Copilot scope and privacy rules for it. `00_START_HERE.md` says no cloud. W1 saw this too. Resolution belongs to Phase 8, but `AGENTS.md` also holds the 200-line rule and the "no unit tests unless requested" rule. Phase 8 changes must keep both. `00_START_HERE.md` says new requirements allow and require unit tests, which conflicts with the AGENTS.md "no unit tests unless requested" rule.
- `AGENTS.md` cites `SPEC_02_REFACTOR_MAX_200_LINES.md`, and `04_CLEANUP.md` lists `SPEC.md`, `SPEC_02_…`, `CODEX_START_HERE.md` as deletion candidates. None of the three exists in the working tree (`ls SPEC* CODEX*` -> no match; root listing has none). They were already removed between `fcf3310` and HEAD (W1 5). Verdict: nothing left to delete; only `AGENTS.md` reference needs fixing.

### 3C. Deletion candidates: who uses them (verdict)

Method: `grep -rnE "mac_live_translator\.<pkg>\b" --include='*.py' .` for external importers, plus `grep -rnE "gui\.<mod>\b"` for each GUI file. Dynamic imports: `grep -rnE "import_module|__import__|importlib"` over all `.py` returned no matches, so there are no dynamic imports. `pyproject.toml` has no `[project.scripts]` and no entry points (read in full). Docs: `README.md` references server and copilot (lines 7-8, 36, 122, 132, 143, 171-178, 189-197, 229).

Verdict key: KEEP, REPLACE-FIRST (live importer in kept code), SAFE-LATER (only referenced by other deletion candidates or shims).

| Candidate | Who uses it (evidence) | Verdict |
|---|---|---|
| `context_service/` | Imported by `gui/window.py:15`, `gui/workers.py:8`, `gui/understanding_{dashboard:11,cards:9,controller:10-11,reading:6}.py`. `server.py` and `api.py` are the only `fastapi`/`uvicorn` users (`server.py:6`, `api.py:6`). README runs `python -m mac_live_translator.context_service.server` (`README.md:122,189`). Imports `copilot` (3) and `meeting` (6) | REPLACE-FIRST: `window.py:15,53-55`. After the new window, SAFE-LATER. |
| `copilot/` | Imported by `window.py:16-17`, `gui/{workers,memory_dialog:19,copilot_actions:8-9}.py`, `context_service/{analyzer:16,engine:23,analysis_pipeline:14}.py`, root `meeting_assistant.py:5-6`, `claude_client.py:5`. Only `copilot/client.py` uses `anthropic` (W1 4.4). `config.CLAUDE_MODEL` used only by `copilot/client.py:13,24,38` | REPLACE-FIRST (`window.py`). SAFE-LATER once `gui/` cloud files and shims are gone. Remove `CLAUDE_MODEL` in the same step (`config.py:12`). |
| `knowledge/` | Imported by `window.py:27`, `gui/workers.py:13`, `copilot/{models:9,assistant:14}.py`, root `knowledge_store.py:5-6` | REPLACE-FIRST (`window.py:27,50`). |
| `meeting/` | Imported by `window.py:28-29`, `gui/workers.py:14-15`, `copilot/*`, `context_service/*`, root `meeting_context.py:5-6` | REPLACE-FIRST. Also note `window.py` uses `context_store.add_segment` as the transcript store (`translation_events.py:52`); new History state must replace that role first, as 04_CLEANUP says. |
| `gui/copilot_actions.py` | `window.py:18`; lazy import of `memory_dialog` inside it (`:48`) | REPLACE-FIRST |
| `gui/copilot_panel.py` | `window.py:19`. Holds `cloud_opt_in`, model combo list (`:49,56`) | REPLACE-FIRST |
| `gui/copilot_panels.py` | `copilot_actions.py:10`. Holds API-key dialog (`:26-52`) | SAFE-LATER (only used by candidate) |
| `gui/memory_dialog.py` | Only lazy import at `copilot_actions.py:48` | SAFE-LATER |
| `gui/understanding_cards.py` | `understanding_reading.py:7` | SAFE-LATER |
| `gui/understanding_controller.py` | `window.py:25,56,106,147,189`; `translation_events.py:54-55` | REPLACE-FIRST: `translation_events.py:52-55` calls `copilot_actions` and controller; must be edited first. |
| `gui/understanding_dashboard.py` | `understanding_panel.py:18`, `understanding_controller.py:12` | SAFE-LATER |
| `gui/understanding_panel.py` | `translation_panel.py:16`. **Also defines `window.compact_vi_live`** (`:165`) which `window.py:138` and `translation_events.py:64,78,107,137` read behind `hasattr` | REPLACE-FIRST. Deleting it silently disables these branches (no error because of `hasattr`). |
| `gui/understanding_reading.py` | `understanding_controller.py:13` | SAFE-LATER |
| `gui/workers.py` | `window.py:26`, `copilot_actions.py:17`, `memory_dialog.py:20`, `copilot_panels.py:19`, `understanding_controller.py:14`. 04_CLEANUP says "if unused as above" | REPLACE-FIRST (`window.py:26,57-58,151-155,190-194`). |
| Root `claude_client.py`, `knowledge_store.py`, `meeting_assistant.py`, `meeting_context.py` | Not imported by any `.py` in repo (grep). Not in README as commands (not checked for external users outside the repo). Import the packages above | SAFE-LATER. Removing them first is also harmless to the app, but they keep the packages "importable"; delete them before the packages. |
| Root `live_pipeline.py` | Not imported by repo code. Wraps `pipeline.live.run` | KEEP until compat decision (04_CLEANUP says so). Not a cloud file. |
| `events.py` (not in the delete list) | No importer (grep) | Not listed. Treat as SAFE-LATER or revive for the event contract. |
| `SPEC.md`, `SPEC_02_…`, `CODEX_START_HERE.md` | Absent from tree already | Nothing to delete. Fix `AGENTS.md` reference. |
| `anthropic` in `pyproject.toml:14`; `uv.lock:24` | Only `copilot/client.py` | SAFE-LATER after `copilot/` goes. |
| `fastapi` (`pyproject.toml:15`, `uv.lock:222`), `uvicorn` (`:16`, `uv.lock:1087`) | Only `context_service/api.py:6`, `server.py:6` | SAFE-LATER after `context_service/` goes. `pydantic` (`uv.lock:751`) and `starlette` (`:956`) are transitive; check whether `huggingface-hub` or `mlx-whisper` still require them after `uv lock`. Not checked. |
| `.env` / `config.load_local_env` | `config.py:45-63`, runs at import; `.gitignore` already ignores `.env` | Keep reading code until cloud removal; then simplify. Never delete the user's `.env`. |

Optional CLI items (`audio/tts.py`, `cli/legacy_session.py`, `cli/legacy_workers.py`): confirmed used by `cli/commands.py:12-13` (`choose_voice, list_voices, play_audio, run_legacy_cli`) and `legacy_workers.py:16` (`play_audio`). `soundfile` is used only in `audio/tts.py:15,59` (grep). Verdict: KEEP (default scope = preserve legacy CLI). If the CLI voice mode is retired, `soundfile` becomes removable. `main.py:1` docstring still mentions legacy interpretation mode.

Dependency order implied by the evidence (matches 04_CLEANUP steps 2-3):
1. Edit `window.py`, `translation_events.py`, `translation_panel.py`, `top_bar.py` (live importers of the cloud stack).
2. Delete GUI leaf files (`understanding_cards/reading/dashboard`, `copilot_panels`, `memory_dialog`), then `understanding_*`/`copilot_*`/`workers` once nothing imports them.
3. Delete root shims, then `context_service/`, then `copilot/`, then `knowledge/` and `meeting/` (`context_service` and `copilot` depend on `meeting`/`knowledge`, not the other way round, except `copilot -> knowledge/meeting`; so `context_service` -> `copilot` -> `knowledge`,`meeting`).
4. Drop deps, `CLAUDE_MODEL`, README sections, update `AGENTS.md`, `uv lock`.

## 4. Commands executed

All read-only, in the repo root:
- `git status -sb`, `git log --oneline -3`
- `ls`, `ls -a`, `ls context/hybrid-translator …`, `find mac_live_translator -name '*.py' | xargs wc -l`
- `cat`/`cat -n` of the files listed in section 2; `cut`/`sed` over W1 report
- `grep -rnE …` (with `--include='*.py'`) for package importers, gui module importers, `import_module|__import__|importlib`, `anthropic|CLAUDE|fastapi|uvicorn`, `soundfile`, `events`, `audio.tts|legacy_*`, `CLAUDE_MODEL|load_local_env`, `setStyleSheet` count
- `grep -nE '^name = "(anthropic|…)"' uv.lock`; `git ls-files`; `grep -n … README.md`
- Note: first grep attempts failed under zsh because `--include=*.py` was unquoted. They were re-run quoted. No output from failed runs was used.

## 5. Actual test results

None. I ran no tests, no `uv`, no compileall, no app, no hardware, no benchmark, no network call. The repo has no tests directory. Every claim above is from static reading. UI sizes, fonts and behaviour were not seen on screen. `git diff --check` was not run by me.

## 6. Blockers

None for this audit. Items that need a Mac run to confirm: `setWindowFlag` + `show()` behaviour for Pin (U5), minimal Qt size hints (U1), busy-spin and stale-thread claims (W1).

## 7. Recommendations

1. Phase 2 must start with lifecycle (generation id, one cancel token tied to Stop, snapshot of `recent_final_en`) before any cache commit. Evidence: `worker_jobs.py:66,110`, `scheduler.py:69`, `translation_events.py:26-29`.
2. Define the new History/Session state in one place first (segment id + revision + generation, EN and VI paired). It replaces `context_store.add_segment` (`translation_events.py:52`), `final_en/final_vi/final_bi` lists and `current_id`. Then `meeting/` has no remaining role.
3. Build the Focus window as new files, not by growing `window.py` (195 lines). Split session lifecycle from layout from the start. Keep `top_bar` device population only as a base.
4. Do not delete `gui/understanding_panel.py` before moving or replacing `compact_vi_live`; the `hasattr` guards hide breakage (`window.py:138`, `translation_events.py:64`).
5. Make the status label visible and stop `stopped` from overwriting errors (U8) in the first UI change; it is the one P0 in the UI.
6. Replace every `.get("latency", 0.0)` display with `—` for missing (U14).
7. Fix `AGENTS.md` dead reference to `SPEC_02_…` and keep the 200-line rule when Phase 8 rewrites it.
8. Legacy CLI: keep as is; `soundfile` stays with it.
9. After deleting `copilot/` and `context_service/`, run `uv lock` and check whether `pydantic`/`starlette` leave `uv.lock`; not verified here.

Skipped or not checked: line-by-line reading of `copilot/`, `context_service/`, `knowledge/`, `meeting/`, other `gui/` files, `theme.py` body and `README.md` body; no runtime check. Risk: line numbers are valid only for HEAD `52ad69b`.
