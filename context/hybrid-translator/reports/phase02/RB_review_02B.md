# RB: Independent review of Phase 02B (exact memory)

Reviewer did not write the code. Repo `/Users/collins/Documents/mac-live-translator`, branch `refactor/hybrid-translator`, HEAD 2eebea5. Diff read: `89f57a5..2eebea5`. No Ollama, Whisper, audio or benchmark was run. Nothing here is verified on hardware. `benchmarks/**` (other worker's untracked files) was not touched.

## Verdict: PASS WITH CONDITIONS (no P0, no P1 blocking). Must-fix list is below.

## Evidence
| Check | Result |
|---|---|
| `git rev-parse --show-toplevel`, branch, HEAD | workspace root, `refactor/hybrid-translator`, 2eebea5 |
| 4 memory test files | 60 passed |
| ONE full `uv run --locked python -m pytest -q` | 116 passed |
| compileall (AGENTS.md path list) | exit 0 |
| `git diff --check` | exit 0 |
| Files over 200 lines | none (max `worker_jobs.py` 188) |
| Mutation checks (copy of 2eebea5 via `git archive` in `/tmp/mut_*`, full `tests/`) | 20 of 20 killed |

Mutations (all KILLED): generation fence off; persist fragments; skip quality gate; no context scope for short text; lower level overwrites higher (Python); SQL upsert without level guard; casefold in normalize; commit incomplete coverage; commit filler; commit on exact-hit tier; drop puts on stop (no flush); writer ignores generation; import trusts "verified" without confirm; default DB on; LRU unbounded; no `seg.finished` guard (duplicate final); model missing from key; import size limit off; disabled persistent still reads; closed memory still serves lookups.

## Requirement check
| Requirement | Verdict | Where |
|---|---|---|
| Conservative normalization (NFC, trim, spaces; case/punct kept) | OK | `memory/normalize.py:15` |
| Context-aware key; short replies need context | OK, see F3 | `normalize.py:20-35`, `engine.py:38-43` |
| Bounded LRU | OK | `session.py:38` |
| SQLite default off, no file/IO when off | OK. Env var `MAC_LIVE_TRANSLATOR_MEMORY_DB` is a second opt-in; fine, document it | `engine.py:110-122` |
| Async writer, non-blocking, failures visible | OK, see F4, F5 | `writer.py` |
| Flush on stop | OK (bounded 3 s) | `writer.py:42`, `live.py` finally |
| Import/export validation, limits, preview, unverified | OK, see F7 | `exchange.py` |
| Provenance + precedence, never overwrite user_verified | OK in RAM and SQL, see F6 | `entry.py:37`, `store.py:55-60` |
| Persist only valid full final | OK. Fragments stay in session RAM only; drafts, filler, partial coverage, hit-only segments are not committed | `engine.py:71`, `reconcile.py:61-66` |
| Low-quality output not stored | OK, with limits (F1, F2) | `quality.py` |
| Generation fence vs stale commit | OK for reset/close/clear, see F4 | `engine.py:61`, `writer.py:74` |
| SQL parameterized | OK (only constants are formatted in) | `store.py` |
| No cloud/network, no text logging | OK. No network import; error strings contain no transcript text | grep of `memory/` |
| Memory off == old behaviour | OK (`memory=None` paths). Only additive `tier` field in events | `worker_jobs.py`, `reconcile.py` |
| Hit uses normal event contract | OK. Hit skips `token()`, then emits `vietnamese_partial` and `vietnamese_final` with `tier` | `worker_jobs.py:113-170` |
| Stop/Start, duplicate final | OK. New `TranslationMemory` per session; `seg.finished` guards double commit | `live.py`, `reconcile.py` |
| 02A fixes intact | OK. Stale/cancel returns, `fail_fragment`, partial-after-cancel unchanged; 02A tests pass | diff + tests |
| Scope creep | None found (no fast model, fuzzy, template, UI) |

## Findings
Severity: P1 = fix before relying on it, P2 = fix soon or document.

### F1 (P2) Quality gate cannot see added negation or swapped numbers
- `memory/quality.py:28-31`. Repro: `check_quality("from 3 to 5", "từ 5 đến 3")` returns `None`. `check_quality("I like it", "Tôi không thích nó")` returns `None`.
- Expected: reject. Actual: stored as `guard_checked`, then reused on every exact hit.
- Fix: compare numbers in order (not `sorted`). Added-negation is hard because "không" also marks questions; document as a known limit.

### F2 (P2) Meaning errors pass the gate
- Tense/person/question loss (`"I will go"` -> `"Tôi đã đi"` stored; `"Do you agree?"` -> `"Bạn đồng ý."` passes). Inherent to a rule-only gate.
- Fix: none required now. Name the limit in the report. Never claim cached output is verified; levels already say `guard_checked`, not verified.

### F3 (P2) "Short reply" threshold is 2 words
- `normalize.py:12`. `scope_for(normalize("Yes, I do."), "")` is `""` (context-free). The answer to "Yes, I do." depends on the question.
- Fix: raise to 3 or 4 words, or treat any sentence starting with yes/no/okay as ambiguous.

### F4 (P2) Check-then-put race, and a lost clear
- `engine.py:61-72`: generation is checked, then `session.put` / `persistent.put(entry, persistent.generation)` runs without the lock. `reset_session` or `clear_persistent` between the two lets one stale entry in. The captured `gen` is not passed to `persistent.put`.
- `writer.py:31-40`: `clear()` uses `put_nowait`. If the queue is full (1000), the SQL clear is dropped. RAM is cleared, rows stay live on disk, they reload on next start. An error is emitted, so it is visible, but a privacy "clear" is not honored.
- Fix: hold one lock for check+put (or pass `gen` through to `persistent.put`). Give `clear` a blocking put with timeout, or a flag the writer checks.
- `generation += 1` is not atomic across threads (`engine.py:88,93,99,105`). Harmless today (only increases), use a lock if more callers appear.

### F5 (P2) Error spam
- `writer.py:81`: every failed batch emits a non-fatal `error` event. A broken DB gives one event per batch.
- Fix: report once per failure state.

### F6 (P2) Level naming and LRU eviction
- LLM output is stored as `guard_checked` (`engine.py:69`). The architecture names it `model_generated`. The label overstates trust.
- `session.py:38`: LRU evicts `user_verified` entries like any other when the cap is hit. Persistent copy survives, session copy does not.
- Fix: label LLM results `model_generated` (or document), and skip verified entries when evicting.

### F7 (P2) Export and import edges
- `exchange.py:45`: export overwrites any path without checks; writes plaintext. It is an explicit user action, so acceptable, but add a confirm in the UI phase.
- `exchange.py:53`: `len(raw)` counts characters for `str`, not bytes.
- `exchange.py:36`: reads private `persistent._index`.
- Duplicate rows in one file: a later `verified: true` row is dropped (`exchange.py:76`).

### F8 (P2) Persistence hygiene
- `store.py:72`: clear is logical delete only. The file still holds English/Vietnamese text. This matches the architecture note, but the user must be told in the UI.
- `store.py:23`: `chmod 0600` covers the DB file, not the `-wal`/`-journal` side files (umask default).
- Stop then fast Start can open the same DB while the old writer still flushes (3 s cap). SQLite locks; the failure is visible.

## Not found
- No thread deadlock found: `PersistentMemory._lock` is held only around RAM operations, never across queue or DB calls. Writer owns the only SQLite connection.
- No negation, you/I, number, name, time or tense key collision: keys use exact text with case and punctuation (confirmed by mutation M7 and tests).
- No regression in 02A fixes.

## Must-fix list (before Phase 03 relies on memory)
1. F4: make clear reliable and close the check-then-put gap.
2. F3: widen the ambiguity rule beyond 2 words.
3. F1: compare numbers in order.
4. Record F2, F6, F8 as known limits in `07_PROGRESS.md`.
F5 and F7 may wait.

## Not verified
Real Whisper/Ollama/hardware runs, Qt event delivery from the writer thread, real SQLite behavior under crash or power loss, memory use at 2,000/10,000 entries, benchmark hit rates. The race in F4 is read from code, not reproduced under load.
