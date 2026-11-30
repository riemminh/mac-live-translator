# Phase 04 INT gate: templates + preloaded integration

Branch `refactor/hybrid-translator`. HEAD before: `df16b9c`. Pushed sha: see last line. Mac meeting smoke: NOT RUN.

## 1. Short-text template fix (task 1)
| Item | Result |
|---|---|
| Rule | `memory/chain.py` no longer uses the 4-word threshold for templates. It uses new `normalize.is_reply_opener` (first word yes/no/ok/okay/yeah/right/sure/exactly/so). Templates still need the engine's own strict anchored match + `check_quality`. Preloaded unchanged (context-independent). |
| `We need 15 days.` | now `template` (`Chúng ta cần 15 ngày.`). Test `test_short_full_sentence_uses_template_but_reply_opener_does_not` |
| `Yes, we need 15 days.` / `So we need 15 days.` | LLM (None from chain), same test |
| Near-miss (subject swap, extra token, wrong unit form) | LLM: `test_short_template_near_misses_fall_to_llm` (4 cases) |
| 15 vs 50, negation | distinct VI: `test_short_template_slots_and_negation_stay_distinct` |
| Longer near-misses (negation, AM/PM, 15/50, extra token) | `test_near_miss_never_returns_the_neighbour_translation`, `test_unsafe_or_unknown_falls_to_llm` (kept) |
| `reconcile_job` lost `template_id` | FIXED: `maybe_finalize(tier_meta=...)`, `reconcile_job` passes `hit.meta`. Test `test_reconcile_keeps_template_meta` |
| `english_final` has no tier | NOT FIXED, documented: it is emitted before translation; the tier is on `vietnamese_partial/final`. |
Files: `memory/{chain,normalize}.py`, `translation/{reconcile,reconcile_job}.py`, `tests/test_phase04_int_chain.py`. Note: `We don't need 15 days.` and `We need 50 days.` correctly hit their own templates (the earlier "never templates" idea was wrong for them: the sentence has a real template).

## 2. Phase 04 benchmark (task 2), REAL run
Artifact: `benchmarks/out/phase04_20261130_151339_6acda7e1.jsonl` (git-ignored; old files kept). Fixture `benchmarks/fixtures/phase04_en.json` sha256 `5ea70bc9569342ec...`. Runner `benchmarks/run_phase04.py` (+ `phase04_core.py`, `phase04_summary.py`), tests `tests/test_benchmark_phase04.py` (stubs, fixture disjoint from packs, template examples, other fixtures).
Conditions: Apple M1 Pro 16 GB, AC power, free memory 43-50%, Ollama 0.40.14 `translategemma:4b` local (I started `ollama serve` and stopped it afterwards; confirmed no process). One inference at a time. 1 untimed warm-up request, 3 warm runs, no cold matrix, no 15-minute soak. Production chain (Config defaults: all domains, templates + preloaded on) and production `translate_stream`. Baseline = memory off, same sentences.

Hits are lookup-only (no inference). Lookup P50/P95 over 3 runs, ms (P95 needs n>=20):
| Group | n | hit rate | tiers (run 0) | hit lookup P50 / P95 | miss lookup P50 / P95 |
|---|---|---|---|---|---|
| inpack (sampled FROM packs, NOT held-out) | 30 | 30/30 | preloaded 30 | 0.011 / 0.020 (n=90) | - |
| template workload (unseen slot values) | 32 | 30/32 = 93.8% | template 30, llm 2 | 0.085 / 0.130 (n=90) | 0.047 / insufficient n (6) |
| held-out unseen | 30 | 0/30 | llm 30 | - | 0.023 / 0.029 (n=90) |
| adversarial vs preloaded | 20 | 0/20 | llm 20 | - | 0.016 / 0.022 (n=60) |
| adversarial vs templates | 19 | 0/19 | llm 19 | - | 0.018 / 0.025 (n=57) |
Phase 02 exact hit lookup: P50 0.018 / P95 0.027 ms (`BM_exact_benchmark.md`). Same order: a dict read.

Total latency per request, ms, hybrid vs LLM-only baseline (3 runs):
| Group | n req | baseline P50 / P95 | hybrid P50 / P95 | LLM calls baseline -> hybrid |
|---|---|---|---|---|
| inpack | 90 | 477 / 583 | 0.017 / 0.030 | 90 -> 0 |
| template | 96 | 559 / 726 | 0.128 / 477 (P95 is the 2 LLM misses) | 96 -> 6 |
| held-out | 90 | 747 / 1102 | 733 / 889 | 90 -> 90 |
| adv preloaded | 60 | 506 / 613 | 494 / 625 | 60 -> 60 |
| adv template | 57 | 608 / 726 | 583 / 719 | 57 -> 57 |
Miss-path latency equals baseline within run noise (differences of 2-5% are noise, not a gain).

LLM calls avoided vs Phase 02 exact-only (real lookups on the same 131 items, empty memory): exact-only 131 calls, chain 71 calls, **45.8% fewer**. Honest note: this workload is DESIGNED to contain preloaded/template-eligible sentences (30 in-pack + 30 template of 131). It is not a prediction for real meetings; on the held-out group the reduction is 0%.

False hits: held-out 0, adversarial 0 (39 near-miss probes), template slot violations (must/forbid VI substrings, e.g. AM vs PM, 15 vs 50, `không`) 0. Failed requests 0. Exit code of the run 0.
Template misses (fell back to LLM, safe): `We need twelve MB.` (word number + MB), `I am not available on May 9th.` (reason not investigated).

Quality spot-check, for human review. Vietnamese curated text and template wording are NOT native-reviewed. Findings:
- Templates copy dates and weekdays verbatim (`Hạn chót là Friday.`, `Tôi rảnh vào Thursday.`, `Ngày phát hành là April 18th.`) and times as `3 PM`. Safe for meaning, but mixed-language text. The LLM baseline gives natural Vietnamese for these (`thứ Sáu`, `ngày 18 tháng 4`), though it also made errors (`Thursday` -> `thứ Tư`, `Is the deadline Monday?` -> `Lá cuối cùng là vào thứ Hai chứ?`, `Do we need 3 weeks?` lost "có cần").
- Preloaded VI vs baseline: some baseline outputs are weaker or wrong (`That doesn't work for me.` -> `Tôi không hài lòng.`, `Let's start the standup.` -> `Bắt đầu buổi họp.`); curated ones read correct to me but need a native check.
- Inclusive `chúng ta` for "we" in templates (T1 note).
Full list below (EN, VI used, LLM baseline VI from run 0).

### Outputs used (every chain hit in the benchmark)
| group | tier | EN | VI used (curated/template) | LLM baseline VI (same EN) |
|---|---|---|---|---|
| inpack | preloaded_exact | Let's discuss this offline. | Chúng ta hãy thảo luận việc này riêng sau. | Chúng ta nên thảo luận vấn đề này một cách riêng tư. |
| inpack | preloaded_exact | Let's start the standup. | Chúng ta bắt đầu buổi standup nhé. | Bắt đầu buổi họp. |
| inpack | preloaded_exact | Congratulations. | Chúc mừng bạn. | Chúc mừng. |
| inpack | preloaded_exact | I think we need a decision. | Tôi nghĩ chúng ta cần một quyết định. | Tôi nghĩ chúng ta cần đưa ra một quyết định. |
| inpack | preloaded_exact | That doesn't work for me. | Cách đó không phù hợp với tôi. | Tôi không hài lòng. |
| inpack | preloaded_exact | Thank you for your help. | Cảm ơn sự giúp đỡ của bạn. | Cảm ơn bạn rất nhiều. |
| inpack | preloaded_exact | Let's move on to the next topic. | Chúng ta hãy chuyển sang chủ đề tiếp theo. | Chúng ta sẽ chuyển sang chủ đề tiếp theo. |
| inpack | preloaded_exact | I will update the document. | Tôi sẽ cập nhật tài liệu. | Tôi sẽ cập nhật tài liệu. |
| inpack | preloaded_exact | Thank you for having me. | Cảm ơn sự tiếp đón của bạn. | Cảm ơn vì đã mời tôi tham dự. |
| inpack | preloaded_exact | Let me send you the link. | Để tôi gửi cho bạn đường dẫn. | Cho tôi gửi đường dẫn này nhé. |
| inpack | preloaded_exact | We don't have enough time. | Chúng ta không có đủ thời gian. | Chúng ta không còn đủ thời gian. |
| inpack | preloaded_exact | I have a question about the role. | Tôi có một câu hỏi về vai trò này. | Tôi có một câu hỏi liên quan đến vai trò này. |
| inpack | preloaded_exact | Thanks for waiting. | Cảm ơn sự chờ đợi của bạn. | Cảm ơn vì đã chờ. |
| inpack | preloaded_exact | I am always willing to learn. | Tôi luôn sẵn sàng học hỏi. | Tôi luôn sẵn sàng học hỏi. |
| inpack | preloaded_exact | I will let you know. | Tôi sẽ cho bạn biết. | Tôi sẽ thông báo cho bạn. |
| inpack | preloaded_exact | What is the status of this task? | Tình trạng của nhiệm vụ này thế nào? | Trạng thái của nhiệm vụ này là gì? |
| inpack | preloaded_exact | Good luck. | Chúc bạn may mắn. | Chúc may mắn. |
| inpack | preloaded_exact | We should refactor this code. | Chúng ta nên tái cấu trúc đoạn mã này. | Chúng ta nên tái cấu trúc đoạn mã này. |
| inpack | preloaded_exact | I pushed my changes. | Tôi đã push các thay đổi của mình. | Tôi đã triển khai các thay đổi của mình. |
| inpack | preloaded_exact | The build passed. | Bản build đã chạy thành công. | Quá trình xây dựng đã thành công. |
| inpack | preloaded_exact | We need to improve performance. | Chúng ta cần cải thiện hiệu năng. | Chúng ta cần cải thiện hiệu suất. |
| inpack | preloaded_exact | I am blocked by the API team. | Tôi đang bị nhóm API chặn. | Tôi đang gặp khó khăn do nhóm API. |
| inpack | preloaded_exact | I would like to learn more about the team. | Tôi muốn tìm hiểu thêm về đội ngũ. | Tôi muốn tìm hiểu thêm về đội ngũ. |
| inpack | preloaded_exact | Goodbye. | Tạm biệt. | Tạm biệt. |
| inpack | preloaded_exact | Do you have any questions for us? | Bạn có câu hỏi nào cho chúng tôi không? | Bạn có câu hỏi nào cho chúng tôi không? |
| inpack | preloaded_exact | Is everything okay? | Mọi thứ ổn chứ? | Có chuyện gì không? |
| inpack | preloaded_exact | Tell me about yourself. | Hãy giới thiệu về bản thân bạn. | Hãy giới thiệu về bản thân. |
| inpack | preloaded_exact | The service is back up. | Dịch vụ hoạt động trở lại. | Dịch vụ đã hoạt động trở lại. |
| inpack | preloaded_exact | Welcome. | Chào mừng bạn. | Chào mọi người. |
| inpack | preloaded_exact | Let me introduce myself. | Để tôi tự giới thiệu. | Xin giới thiệu với mọi người. |
| template | template/meeting_start | The meeting starts at 9 AM. | Cuộc họp bắt đầu lúc 9 AM. | Cuộc họp bắt đầu lúc 9 giờ sáng. |
| template | template/meeting_start | The meeting starts at 4:30 PM EST. | Cuộc họp bắt đầu lúc 4:30 PM EST. | Cuộc họp bắt đầu lúc 16:30 giờ của vùng Eastern Standard Time. |
| template | template/meeting_start | The meeting starts at 11 AM. | Cuộc họp bắt đầu lúc 11 AM. | Cuộc họp bắt đầu lúc 11 giờ sáng. |
| template | template/meeting_start | The meeting starts at 7 PM. | Cuộc họp bắt đầu lúc 7 PM. | Cuộc họp bắt đầu lúc 7 giờ tối. |
| template | template/meeting_end | The meeting ends at 5 PM. | Cuộc họp kết thúc lúc 5 PM. | Cuộc họp kết thúc vào 17:00. |
| template | template/meeting_end | The meeting ends at 10:15 AM. | Cuộc họp kết thúc lúc 10:15 AM. | Cuộc họp kết thúc lúc 10:15 sáng. |
| template | template/meeting_start_neg | The meeting doesn't start at 8 AM. | Cuộc họp không bắt đầu lúc 8 AM. | Cuộc họp không bắt đầu lúc 8 giờ sáng. |
| template | template/meeting_start_q | Does the meeting start at 2 PM? | Cuộc họp có bắt đầu lúc 2 PM không? | Cuộc họp bắt đầu lúc 2 giờ chiều không? |
| template | template/deadline | The deadline is June 12th. | Hạn chót là June 12th. | Thời hạn là ngày 12 tháng 6. |
| template | template/deadline | The deadline is Friday. | Hạn chót là Friday. | Thời hạn là thứ Sáu. |
| template | template/deadline_neg | The deadline is not October 3rd. | Hạn chót không phải là October 3rd. | Thời hạn không phải là ngày 3 tháng 10. |
| template | template/deadline_q | Is the deadline Monday? | Hạn chót là Monday phải không? | Lá cuối cùng là vào thứ Hai chứ? |
| template | template/need | We need 40 hours. | Chúng ta cần 40 giờ. | Chúng ta cần 40 giờ. |
| template-MISS | llm | We need twelve MB. | (fell back to LLM) | Chúng ta cần 12 MB. |
| template | template/need_neg | We don't need 7 days. | Chúng ta không cần 7 ngày. | Chúng ta không cần 7 ngày. |
| template | template/need_q | Do we need 3 weeks? | Chúng ta có cần 3 tuần không? | Chúng ta cần 3 tuần? |
| template | template/take | It will take 20 minutes. | Sẽ mất 20 phút. | Sẽ mất khoảng 20 phút. |
| template | template/take_neg | It will not take 8 hours. | Sẽ không mất 8 giờ. | Không mất 8 tiếng. |
| template | template/take_q | Will it take 2 days? | Sẽ mất 2 ngày phải không? | Sẽ mất 2 ngày không? |
| template | template/build_takes | The build takes 45 seconds. | Bản build mất 45 giây. | Thời gian xây dựng mất 45 giây. |
| template | template/build_takes | The build takes 12 minutes. | Bản build mất 12 phút. | Quá trình xây dựng mất 12 phút. |
| template | template/file_size | The file is 250 MB. | Tệp có dung lượng 250 MB. | Kích thước của tệp là 250 MB. |
| template | template/file_size | The file is 3.5 GB. | Tệp có dung lượng 3.5 GB. | Kích thước của tệp là 3.5 GB. |
| template | template/release_date | The release date is April 18th. | Ngày phát hành là April 18th. | Ngày phát hành là ngày 18 tháng 4. |
| template | template/percent_done | We are 75 percent done. | Chúng ta đã hoàn thành 75 phần trăm. | Chúng ta đã hoàn thành khoảng 75%. |
| template | template/percent_sign_done | We are 90% done. | Chúng ta đã hoàn thành 90%. | Chúng ta đã hoàn thành khoảng 90%. |
| template | template/available | I am available on Thursday. | Tôi rảnh vào Thursday. | Tôi có thể tham gia vào thứ Tư. |
| template-MISS | llm | I am not available on May 9th. | (fell back to LLM) | Tôi không có mặt vào ngày 9 tháng 5. |
| template | template/store_opens | The store opens at 8 AM. | Cửa hàng mở cửa lúc 8 AM. | Cửa hàng mở cửa lúc 8 giờ sáng. |
| template | template/store_closes | The store closes at 9:30 PM. | Cửa hàng đóng cửa lúc 9:30 PM. | Cửa hàng đóng cửa lúc 9:30 tối. |
| template | template/it_is_time | It is 6 PM. | Bây giờ là 6 PM. | Đến 6 giờ chiều. |
| template | template/it_is_time | It is 11:45 AM. | Bây giờ là 11:45 AM. | Hiện tại là 11:45 sáng. |

## 3. Phase 04 gate checklist (phases/04)
All tests below are unit/offscreen with stubs unless marked. They ran in the full suite (598 passed).
| Checklist item | Evidence (tests in `tests/`) | Status |
|---|---|---|
| Slot roundtrip | `test_phase04_templates_slots::test_number_roundtrip`, `test_time_kept_verbatim`, `test_units`; per-template self-test in `test_phase04_templates_data` | PASS |
| Punctuation | `test_phase04_templates_match::test_whitespace_normalized_but_case_and_punctuation_kept` | PASS |
| Decimal | `test_decimals_and_ambiguous_numbers`; `test_number_rejects_ambiguous_or_malformed` | PASS |
| Timezone | `test_ampm_and_timezone`, `test_time_rejects` | PASS |
| AM/PM | `test_pm_and_am_stay_distinct`, `test_phase04_int_chain::test_template_hit_slots_and_not_cached`; benchmark must/forbid 0 violations | PASS |
| Ambiguous date | `test_ambiguous_dates_rejected`, `test_date_rejects`; benchmark probe `The deadline is 03/04.` -> LLM | PASS |
| Negation | `test_negation_matches_only_negative_template`, `test_short_template_slots_and_negation_stay_distinct`; benchmark 0 false hits | PASS |
| Extra token / subject / tense | `test_subject_modality_tense_extra_tokens`, `test_short_template_near_misses_fall_to_llm`; benchmark 39 adversarial probes, 0 hits | PASS |
| 15 vs 50 | `test_15_and_50_are_distinct`, `test_15_vs_50_distinct`, `test_near_miss_never_returns_the_neighbour_translation` | PASS |
| Preloaded enabled/disabled | `test_disabled_domain_entries_absent`, `test_unknown_domain_raises`, `test_phase04_int_chain::test_switches_and_domains` | PASS |
| Duplicate | `test_conflicting_duplicate_across_domains_is_error`, `test_conflict_inside_one_pack_is_error`, `test_identical_duplicate_is_reported_and_kept_once` | PASS |
| Provenance | `test_entry_errors_are_clear`, `test_pack_errors_are_clear`, `test_every_pair_passes_quality_gate_and_is_curated_scope` | PASS |
| Curated / user_verified not overwritten | `test_preloaded_never_replaces_user_verified`, `test_phase04_int_chain::test_exact_precedence`, `test_preloaded_and_templates_never_reach_the_store_or_survive_clear` | PASS |
| Namespace / cache versioning | `test_policy_changes_with_every_input`, `test_old_namespace_entries_unreachable_not_deleted` | PASS |
| Fallbacks on unsafe input | `test_unsafe_or_unknown_falls_to_llm`, `test_broken_data_disables_only_that_tier`, `test_unsafe_entries_rejected`, `test_quality_gate_failure_falls_back`; benchmark held-out 0/30 hits | PASS |
| No held-out answers in preloaded | `test_no_preloaded_sentence_is_a_fixture_or_test_sentence` (scans fixtures incl. `phase04_en.json` and test literals), `test_benchmark_phase04::test_fixture_is_disjoint_*` | PASS |
| Actual lookup P50/P95 and LLM reduction | section 2 (real M1 Pro run) | PASS (synthetic workload; 45.8% vs exact-only; 0% on held-out) |
| Quality | section 2 list | USER REVIEW REQUIRED (no native review) |
| All tests / compile / diff | section 4 | PASS |

## 4. Final gate (run once, after all fixes)
| Command | Exit | Result |
|---|---|---|
| `uv sync --locked` | 0 | Audited 59 packages |
| `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q` | 0 | 598 passed (0 failed) in 15 s |
| `uv run --locked python -m compileall -q mac_live_translator benchmarks tests ui.py main.py claude_client.py knowledge_store.py live_pipeline.py meeting_assistant.py meeting_context.py` | 0 | `templates`, `preloaded`, `memory` are under `mac_live_translator` |
| `git diff --check` | 0 | clean |
| .py files over 200 lines (outside `.venv`, `.git`) | - | none |
| Network in app code | - | only `translation/ollama.py` (`requests`, `OLLAMA_URL = http://127.0.0.1:11434`); legacy `copilot/` (Claude) untouched and excluded from the translation path; `test_package_has_no_write_or_network_path` covers `preloaded` |
| Persistent default OFF, no file created | - | `Config.memory_persistent=False`; `test_build_memory_persistent_off_by_default`, `test_defaults_persistent_off_no_file_created`; no `*.db`/`*.sqlite` found in the repo after the run |
| Env var cannot enable persistence | - | `test_env_set_config_off_opens_nothing`, `test_env_set_config_off_even_with_explicit_path` (`test_preflight_mem_privacy.py`) |
Benchmark run (section 2) exit 0. Pre-existing unstaged change `.kiro/steering/testing-rules.md` is not mine and not staged.

## 5. Preflight verification (the 7 fixes)
Level: U = unit test, Q = offscreen Qt test. None ran on a real Mac screen, with real audio or in a real meeting.
| # | Fix | Tests | Level |
|---|---|---|---|
| 1 | Env cannot enable persistence | `test_preflight_mem_privacy`: `test_env_set_config_off_opens_nothing`, `..._even_with_explicit_path`, `test_config_on_uses_env_path`; PA says 3 failed on pre-fix code (stash check by PA) | U |
| 2 | Delete-memory button wired, disabled with explanation | `test_preflight_ui_delete_debug`: `test_delete_disabled_without_file_or_helper`, `test_delete_confirm_and_cancel`, `test_delete_failure_is_shown`; helper tests in `test_preflight_mem_*` | Q |
| 3 | Stale revision fences (partial, revision, cancel, final) | `test_preflight_state_revision`: `test_revision_fence` (22 rows), `test_cancel_blocks_late_partials_of_cancelled_run_but_not_newer`, `test_missing_revision_never_clobbers_newer_data_or_crashes`, `test_malformed_revision_is_ignored`. Limit: `asr/segmentation.py:129` cancel has no revision (handled defensively) | U |
| 4 | Ordered bounded EventBuffer, no silent critical drops | `test_preflight_state_buffer`: `test_interleaved_order_of_critical_events_is_arrival_order`, `test_bound_with_only_drafts_drops_oldest_and_counts`, `test_critical_flood_loses_nothing_and_warns_once_visibly`, `test_thread_smoke_no_critical_lost_and_order_kept`. `max_critical` is a soft cap: warns, never drops | U |
| 5 | Mini shows errors/warnings | `test_preflight_ui_mini` (3 tests) | Q |
| 6 | Routing diagnostics | `test_preflight_ui_routing` (8 tests, fake device lists), `test_blocked_start_shows_first_reason_in_focus`. Multi-Output members, volume, real audio path: not verifiable | U/Q |
| 7 | Stitched multi-fragment translations not in full cache | `test_preflight_mem_stitch`: `test_stitched_final_not_committed_nor_served`, `test_single_whole_sentence_final_is_committed`, `test_reconciled_whole_pass_is_committed` | U |

## 6. Known limits
- Vietnamese curated text is NOT reviewed by a native speaker. Data files: `mac_live_translator/preloaded/data/{daily,interview,workplace,software}.json` (185 pairs) and `mac_live_translator/templates/data/templates_v1.json` (23 templates). USER REVIEW REQUIRED before relying on them in meetings. The quality gate is heuristic.
- Templates keep dates, weekdays and times in English inside Vietnamese text.
- Hit/miss numbers come from a designed workload; they do not predict real meetings.
- `asr/segmentation.py:129` emits cancel without revision. `english_final` has no tier.
- Template misses for `We need twelve MB.` and `I am not available on May 9th.`: safe LLM fallback, cause not examined.
- NOT RUN: real-meeting smoke on Mac, UI paint time, 15-minute soak, cold-run matrix, audio replay. Phase 01 stays BLOCKED-HARDWARE.

## 7. Blockers
None. Next: Phase 05 only after independent review and user approval.

Pushed sha: 1f83172 (commit "phase04: integration, benchmark, gate, progress")
