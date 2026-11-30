# Phase 05 integration gate (fast model qualification)

Integration owner. Branch `refactor/hybrid-translator`, workspace root verified (`git rev-parse --show-toplevel` = `/Users/collins/Documents/mac-live-translator`). HEAD before: `ebd4d12` (phase05-BM). HEAD after: see section "Commit".
Decision applied (conductor, pre-set rules in `BM_fastmodel.md`): **NO-GO** for `Helsinki-NLP/opus-mt-en-vi` (CT2 INT8). TranslateGemma (`translategemma:4b`) stays the default. No adapter built. No new benchmark or inference in this step.

## Gate commands (run once, after the fix below)
| Command | Exit | Result |
|---|---|---|
| `uv sync --locked` | 0 | 81 resolved, 59 audited |
| `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q` | 0 | **751 passed**, 0 failed |
| `uv run --locked python -m compileall -q mac_live_translator benchmarks tests ui.py main.py claude_client.py knowledge_store.py live_pipeline.py meeting_assistant.py meeting_context.py` (covers templates, preloaded) | 0 | - |
| `git diff --check` | 0 | - |
| `find . -name '*.py' -not -path './.venv/*'` + `wc -l`, filter > 200 | - | none over 200 lines |
| `git diff c6987f9 -- pyproject.toml uv.lock` | - | empty (0 bytes): no ctranslate2/sentencepiece dependency |
| grep network calls in `mac_live_translator`, `ui.py`, `main.py` (non-legacy) | - | only `requests` in `translation/ollama.py` to `OLLAMA_URL = "http://127.0.0.1:11434"` (`config.py:9`). Legacy copilot excluded (not extended). |
| persistent memory default | - | `config.py:45` `memory_persistent: bool = False`; `memory_persist_unverified: bool = False` |

First full run (before fix): exit 1, 2 failed / 749 passed, both in `tests/test_benchmark_phase04.py`.

## Fixes made at the gate (defects exposed by Phase 05 changes)
| Test | Cause | Fix | File |
|---|---|---|---|
| `test_fixture_is_disjoint_from_packs_templates_and_other_fixtures` | BM added `fastmodel_set.json` / `fastmodel_review.json`, copied on purpose from the Phase 04 held-out set, so the "disjoint from other fixtures" check saw overlap. | Skip `fastmodel_*` fixtures in `other_fixture_strings` (derived eval set, not a leak). The pack/template-example disjointness checks are unchanged. | `tests/test_benchmark_phase04.py` |
| `test_lookup_pass_no_false_hits_and_exit_zero` | FA (templates 1.1.0) now localizes time/date ("9 AM" -> "9 giờ sáng", "June 12th" -> "ngày 12 tháng 6"). The Phase 04 fixture's `must`/`forbid` still asked for the English slot, so 18 correct outputs counted as violations. FA did not run this test (its targeted list did not include it). | Localized `must` with FA's exact mapping and swapped `forbid` "PM" -> ["chiều","tối"], "AM" -> ["sáng"] for those 18 items. Outputs were checked one by one against the FA table before editing. | `benchmarks/fixtures/phase04_en.json` (new sha256 `419795af…0051`) |

Consequence: Phase 04 benchmark raw artifacts recorded with the old fixture (sha `5ea70bc9…`) are not directly comparable on the slot-violation metric; hit rates are unaffected (same EN texts).

## Phase 05 gate checklist (`phases/05_FAST_MODEL.md`)
| Item | Status | Evidence |
|---|---|---|
| Actual install/license/revision validated | **PASS** | `RS_candidate.md`: license `apache-2.0` (HF API + README), revision `989c9fb9ec63987901022baf0182dcec3e149be6`, `pytorch_model.bin` sha256 `50eec80a…7a99` matches HF LFS oid, wheels `ctranslate2-4.9.1-cp312-cp312-macosx_11_0_arm64` and `sentencepiece-0.2.3-cp312-cp312-macosx_11_0_arm64`, CPython 3.12.12 arm64. Installed only in `/tmp/p05-venv`, not in the project. |
| Held-out quality and critical errors reviewed; not worse on acceptance set | Reviewed: **NOT QUALIFIED** | `BM_fastmodel.md`: candidate 17 critical flags vs Gemma 6 (18 incl. one minor address flag); mean adequacy 1.12 vs 1.68. Rules 1 and 2 FAIL. Fallback behavior: not applicable (no adapter). |
| Actual P50/P95 and concurrent ASR impact measured | **Measured** (preliminary) | CT2 intra2 beam4 P50 51.4 / P95 91.8 ms vs Gemma P50 614.1 / P95 903.0 ms; Whisper P50 +4.4% with CT2, +68.4% with Gemma; peak RSS 175 MB. Caveat: n=25 translations, n=6 Whisper chunks, one warm run; no cold runs; `top` CPU NOT RUN. |
| Adapter mock tests incl. timeout/error/cancellation; no network runtime | **NOT APPLICABLE** | No adapter built because NO-GO. Benchmark runner has 13 unit tests (`tests/test_phase05_bench_core.py`). |
| No forced default switch without evidence | **PASS** | `git diff c6987f9 -- pyproject.toml uv.lock` empty; default translator unchanged. |
| All tests/compile/diff, progress | **PASS** | Gate table above (751 passed); `07_PROGRESS.md` updated. |

## Pre-implementation fixes verification
| Fix | Owner/commit | Tests | Result (source) | Verified how |
|---|---|---|---|---|
| Number parser and quality guard share one token definition | FA `9059e02` | `tests/test_phase05_templates_numbers.py`: `test_parser_accepted_means_guard_accepts_own_output`, `test_parser_rejected_has_documented_reason`, `test_guard_rejects_changed_or_reordered_numbers`, `test_year_duration_and_percent_words_are_consistent`, `test_every_template_example_parser_and_guard_agree` | FA targeted 411 passed; gate full 751 passed | unit only |
| Deterministic date/time localization, exact mapping, `template_set_version` 1.1.0 | FA `9059e02` | `tests/test_phase05_templates_time.py`: `test_period_by_hour_table`, `test_exact_localization`, `test_values_and_order_preserved_and_am_pm_distinct`, `test_unsupported_forms_fall_back`, `test_guard_rejects_wrong_localization`, `test_template_self_check_rejects_wrong_localization`, `test_template_set_version_change_moves_cache_namespace` | FA targeted 411 passed; gate full 751 passed (after fixture fix above) | unit + Phase 04 lookup pass (no inference) |
| `run_replay` persistent memory only by explicit `--memory-db` | FB `5eba2bc` | `tests/test_phase05_replay_config.py`: `test_env_without_flag_means_no_persistence`, `test_flag_opens_db_at_that_path_and_ignores_env`, `test_defaults_match_production_and_knobs_are_threaded` | FB targeted 107 passed; gate full 751 passed | unit only; replay NOT RUN |
| Revision fence edge cases + cancel carries revision | FB `5eba2bc` | `tests/test_phase05_fences_state.py` (21 cases: cancel up to revision, late partial after cancel, id N vs N+1, final replacement, equal-revision partial, None vs int, new session, freeze/resume); `tests/test_phase05_fences_emit.py::test_overflow_cancel_carries_revision` (fails pre-fix, per FB) | FB targeted 107 passed; gate full 751 passed | unit only (stubbed `transcribe`); Qt/live NOT RUN |

## Findings
1. **NO-GO for opus-mt-en-vi.** Fast (P50 51 ms vs 614 ms) and light on Whisper (+4.4%), but worse quality: AM/PM flip ("3 PM" -> "3 giờ sáng", id 13), "March 32nd" -> "năm 32" (id 24), dropped name "John" (id 23), garbled jargon ("memory leak", "reproduce the bug", "build", "migration"). 17 vs 6 critical flags; adequacy 1.12 vs 1.68.
2. **TranslateGemma also fails on this set**: id 4 list-lead-in omission; id 9 duplicated text with quote/arrow artifact; id 14 invented PM "15:30" for "3:30"; id 15 silently changed "25 PM" to "14:00". Phase 06+ guards must catch such outputs. The `check_quality` signal rejected 7/25 for both models and has false positives (e.g. "1.000", "tháng 3").
3. **Resource contention risk:** Whisper decode P50 rose +68.4% (202.1 -> 340.3 ms) while TranslateGemma translated concurrently (n=6 chunks, one run). Re-measure on a longer run before Phase 06 relies on it.
4. Vietnamese review was done by an AI, not a native speaker. **USER REVIEW REQUIRED** for `benchmarks/fixtures/fastmodel_review.json` (especially ids 5, 10, 18, 20 and address words).
5. Other candidates only if the user asks (same set and rules). Fast-only diagnostic and adapter not built.

## Benchmark artifacts (from BM, git-ignored, sha256 recomputed)
- `benchmarks/out/fastmodel_gemma_20261130_152634_424ee954.jsonl` `9df0f6d306528d0788a97c9fa12955e6713b7ef47eb3679d27f2fe6174324d4b`
- `benchmarks/out/fastmodel_ct2_20261130_152659_4e8dcfd4.jsonl` `8f618445ef660f5a23e0003adb0708de79c5947fb724584990a625b2fc8d7cf1`
- `benchmarks/out/fastmodel_ct2loop_20261130_152749_d8486dd6.jsonl` `e5060ee02f51bf5bd92c6540d1c0adbe28ac619fb8919b9186016cbdcd2de198`
- `benchmarks/out/fastmodel_whisper_20261130_152745_83224e46.jsonl` `6b4b5faa5f8d18b72ec29c108a3ef8ff284fd7c2aa562e77ff3600934e78757b`

## NOT RUN
- Mac meeting smoke (BlackHole, real Qt UI), 15-minute stress, replay with real Whisper/Ollama.
- Cold runs, repeated warm runs (3+), `top` CPU capture, longer concurrent Whisper run.
- Adapter tests (no adapter). Native-speaker review.

## Rollback
Delete `benchmarks/run_fastmodel.py`, `benchmarks/fastmodel_*.py`, `benchmarks/ct2_worker.py`, `benchmarks/fixtures/fastmodel_*`, `tests/test_phase05_bench_core.py`. No production dependency changes. FA/FB: `git revert 9059e02` / `git revert 5eba2bc` (revert of FA also needs the `phase04_en.json` fixture change reverted).

## Commit
`20e2d08` 'phase05: integration gate and progress (fast model NO-GO)', pushed to `origin/refactor/hybrid-translator` (`c6987f9..20e2d08`, no force). `git status -sb` after push: up to date with origin. This sha note is a follow-up commit.

Next: Phase 06 only after independent review and user approval.
