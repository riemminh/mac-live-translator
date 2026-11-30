# Phase 02B: exact translation memory

Branch `refactor/hybrid-translator`, started from HEAD 89f57a5. No Ollama, Whisper, audio or benchmark was run. Nothing here is verified on hardware.

## Task status
| Bullet | Status |
|---|---|
| Conservative normalization (NFC, trim, collapse spaces; case, punctuation, numbers kept) | DONE |
| Context-aware exact RAM cache, key = src/tgt, text, kind, scope, policy, model; bounded LRU (default 2000) | DONE |
| Short replies (<= 2 words) need context to hit; context-free only for curated entries | DONE |
| SQLite store, default off, no file, parameterized SQL, schema version, one writer thread, bounded queue, batches, flush on stop | DONE |
| DB failures visible (non-fatal `error` event), never block | DONE |
| RAM index bounded (default 10000); opt-out purges index and stops reads/writes; clear = logical delete | DONE |
| JSON import/export: schema/version/lang, size and count limits, duplicates, dry-run preview, unverified by default | DONE |
| Levels model_generated < guard_checked < user_verified, deterministic, never overwrite verified, no auto upgrade | DONE |
| Persist only a completed FULL final that passed the quality policy | DONE |
| Generation fence + writer ordering (no stale commit after reset/clear) | DONE |
| Engine entry wrapping Ollama; memory off = old behaviour; hit goes through normal partial/final events with `tier` | DONE |
| Session reset clears session memory | DONE (`reset_session`; a new pipeline run also builds a fresh memory) |
| Review RA F4 (dedup/queue-full duplication in `asr/segmentation.py`) | NOT DONE: file is not mine; harmless per RA |
| UI to show tier, verify, import, export, clear | NOT DONE: no new UI by order. Service API only |

## Files and lines
New `mac_live_translator/memory/`: `__init__` 1, `normalize` 35, `entry` 39, `quality` 41, `session` 52, `store` 75, `writer` 82, `persistent` 74, `engine` 122, `exchange` 115.
Edited: `translation/worker_jobs.py` 188, `worker.py` 58, `reconcile.py` 89, `models.py` 62, `pipeline/live.py` 130, `config.py` 68. (`reconcile.py` and `models.py` were not on the owned list. The edits are small and needed: `tier`/`mem_gen` on `Fragment`, final commit and `tier` in `maybe_finalize`.)
Tests: `tests/test_memory_core.py` 133, `_store` 175, `_jobs` 143, `_exchange` 84. All .py files <= 200 lines.

## Design decisions
- Scope: text of more than 2 words is context-free (scope ""). Text of 2 words or fewer uses a hash of the previous context; with no context it is never stored and never hit. Curated scope "*" is checked on every lookup.
- Kinds: fragment results go to the session cache only. A full final goes to session and, if enabled, to SQLite. A fragment lookup also tries the full key, because an exact English string has one translation.
- guard_checked = model output that passed `quality.py` (empty, markup, length, length ratio, untranslated copy, digits, negation, capitalized names). model_generated is used only by unverified imports. Failing output is stored nowhere.
- Full final is committed only when the final has an LLM-made part (not pure hits), covers all words (`covered == total`), is not filler, and all fragments share one memory generation. `seg.finished` makes the commit happen once.
- Equal level never replaces (first write wins). SQL upsert enforces the same rule.
- Reconcile job tries a full-key hit before the LLM.
- Speculative drafts never touch memory.
- Clear is a logical delete (`deleted=1`). Rows stay in the file until it is deleted; this is not secure erase.
- Opt-out (`disable_persistent`) purges the RAM index and stops reads and writes. Disk rows stay until `clear_persistent`.
- Imports: all `model_generated`; `verified: true` rows become `user_verified` only with `confirm_verified=True`. Scope "*" is kept only for confirmed rows. Export writes a file only when called.
- Config: `memory_enabled` (default True, session RAM only), `memory_session_cap`, `memory_db_path` ("" = off), `memory_index_cap`. Env `MAC_LIVE_TRANSLATOR_MEMORY_DB` also opts in. DB file mode 0600, folder 0700.

## Commands
| Command | Exit |
|---|---|
| `uv run --locked python -m pytest -q tests/test_memory_*.py` | 0, 60 passed |
| `uv run --locked python -m pytest -q` (full, once at the end) | 0, 116 passed (56 before) |
| `uv run --locked python -m compileall -q <AGENTS.md path list>` | 0 |
| `git diff --check` | 0 |

## What the tests prove (60)
- Core: exact hit/miss; near-miss pairs do not collide (negation, you/I, 15 vs 50, John/Peter, 3 PM/3 AM, tense); Yes/No by context; curated only when explicit; model namespace; 8 quality rejects; LRU cap; precedence; reset fences an in-flight commit.
- Store: no file by default; baseline flag; restart reload (fragments not saved); file mode 0600; opt-out; clear is logical; index cap; DB never overwrites verified; failing open and failing write give a visible non-fatal error, commit takes < 0.5 s; full queue drops and reports; old-generation put dropped.
- Jobs: miss calls LLM, hit does not and shows `tier`; memory off calls LLM each time; duplicate final commits once; Stop/Start race; stale revision; EOF-without-done; low quality; draft never stored; only full final persists and survives restart; uncovered final not stored; verified not upgraded by a hit.
- Exchange: 6 malformed inputs; bad rows; size/count/text limits; dry-run; duplicates; unverified default; confirm; no overwrite of verified; "*" scope; explicit export round trip.

Mutation check (copy in /tmp, 12 mutants, not committed): key ignores context, casefold key, no precedence, no generation fence, persist fragments, no quality gate, writer ignores generation, read after opt-out, no coverage check, import always verified, unbounded LRU, no final commit. All 12 are killed by a named test. Three survived at first (writer generation, read after opt-out, coverage); I added tests for them. A naive implementation fails: Yes/No context, near-miss pairs (if case/punctuation folded), precedence, reset fence, fragments persisted, quality, opt-out, import trust.

## Known limits
- `shortcut:` Quality policy is rules only: spelled-out numbers, pronouns, tense and time-of-day are not checked. Near-miss safety comes from exact keys, not from the guard.
- Names check can refuse good output (a name transliterated into Vietnamese). It then is just not cached.
- Hit on a fragment shows the stored VI in the same partial event; no streaming, so first-token for hits is immediate but untimed.
- If a reconcile hit replaces the joined fragments, the stored full entry is not rewritten.
- Queue full or DB down loses that write (reported). Writes still queued when the app is killed are lost; Stop flushes with a 3 s cap.
- `.gitignore` has no DB entry. The default path is outside the repo; not my file.
- Context stays off in prompts (`USE_CONTEXT = False`); the context is used only for scoping short replies.
- No hardware, Ollama or benchmark run. Exact-hit benchmark is NOT RUN (out of scope for this item).

## Enable / roll back
- Enable persistent memory: `Config(memory_db_path="~/Library/Application Support/mac-live-translator/memory.db")` or `export MAC_LIVE_TRANSLATOR_MEMORY_DB=<path>`.
- Roll back to LLM-only baseline: `Config(memory_enabled=False)`. Then `build_memory` returns None, no lookup, no commit, no file.
- Remove saved data: `TranslationMemory.clear_persistent()` (logical) or delete the file.

## Blockers
None.
