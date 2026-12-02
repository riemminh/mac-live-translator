# Phase 06.2 B: logging correlation and session_end (worker LB)

## Root cause of the missing session_end
1. The closing record was named `session_summary`, never `session_end`, so a reader looking for `session_end` never finds one.
2. The log `session_20261201_120620_s1.jsonl` also has no `stopped`, no summary, last line is a `health` event. So the process ended without Stop and without `closeEvent` (kill / Ctrl-C / SIGTERM). The logger thread is a daemon, nothing closed it. Line buffering kept every earlier line on disk.
3. `close()` put the summary on the same bounded queue; a full queue could drop it.

## Changes
- `pipeline/session_logger.py`: `close(timeout, reason)` is idempotent. The writer thread drains the whole queue, then writes `session_end` as the last line, then flush+close. No queue sentinel. `reason`: `stop` (default), `error` (a fatal `error` event was logged), `quit` (window close or `atexit`). `atexit` hook ends the file on normal interpreter exit and Ctrl-C. Records now carry top-level `segment_id` and `job_id` next to `session`, `id`, `revision`.
- `pipeline/session_stats.py` (new, split out for the 200-line rule): counters in `session_end` (segments, finals, engine calls by job, memory lookups by tier, commits, drops).
- `gui/session_runner.py`: `log_applied()` replaces `log_ui_applied`. `close_logger(reason)`.
- `gui/main_window.py`: `caption_applied` is logged once per drain, after the render, and only if the visible tuple (pair id, VI text, VI status, pending EN) changed. Other `ui_applied` only for banner/status/history changes (before: every event, 674 of 1597 lines in the real log). `closeEvent` closes with `quit`.
- `caption_applied` fields: session, id/segment_id, revision, job_id, applied_kind (event), caption_kind (draft|stable|final|incomplete), tier, pair_id, text_hash, en_hash, applied_at; `text`/`en` only with transcripts on.

## Boundary kind (task 3): not produced yet
`asr/segmentation.py` (LC) emits nothing about it. The logger copies event fields, so `boundary` shows up automatically. LC must add to `english_final` (and `segment_end` if added) the field:
`boundary`: `"natural"` (pause >= 0.55/0.85 s after >= 1.2 s, segmentation.py:176 first branch), `"forced_max_len"` (samples >= 7 s, second branch), `"forced_overflow"` (audio overflow path, line ~137), `"forced_stop"` (Stop flush). Values are my proposal from those branches, not existing code.

## Correlation (task 4)
Job events from LA already carry `job_id/job_kind/segment_id/job_revision`; now lifted to top-level. `memory_lookup`/`memory_commit` (hit, tier, stored, reason) are logged and counted, but memory/* does not attach segment_id or job_id to them. Joining them to a segment needs a change in `memory/` (not mine). No analysis helper added.

## Tests (stubbed pipeline, no inference)
`tests/test_session_logger_end.py`: Start/Stop twice, last line is `session_end` (reason stop), `stopped` just before it, new file and session id on restart, no EN/VI text with transcripts off; reason error/quit, idempotent, 500 queued events all flushed before the end line; caption_applied only on visible change, text only with transcripts on.
Run: `session_logger*.py` 9 passed; `-k "logging or session or runner or main_window or drain"` 34 passed; compileall ok; `git diff --check` clean. Existing export/privacy tests pass. Real app run: NOT RUN (no GUI/hardware).

## Limits / rollback
SIGKILL cannot be caught: that log still ends without `session_end`; a reader should treat that as a crash. SIGTERM is not handled (no handler added in `gui/app.py`). `session_summary` renamed to `session_end`; old logs differ. Rollback: revert the commit.
