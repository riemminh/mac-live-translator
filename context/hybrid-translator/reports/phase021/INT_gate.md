# Phase 02.1 integration gate

Nhánh `refactor/hybrid-translator`, HEAD trước tích hợp `dc3a46d`. Sha đã push: xem cuối file.

## 1. Wiring (B2 blockers)
| Chỗ nối | Sửa | Test |
|---|---|---|
| `translation/worker.py` -> `execute_speculative_job(..., stop, memory)` | thêm `memory` | `test_translation_worker_passes_memory_to_speculative` |
| `pipeline/live.py` -> `run_asr_worker(..., memory)` -> `handle_final` -> `maybe_finalize` | thêm `memory` | `test_live_passes_memory_to_asr_worker` (kiểm nguồn), `test_handle_final_without_remainder_finalizes_with_memory` |
| `reconcile_job.py` (2 chỗ) và `worker_jobs.py` -> `maybe_finalize(stop=stop)` | thêm `stop` | `test_reconcile_job_passes_stop_to_finalize`, `test_fragment_job_passes_stop_to_finalize` (kiểm nguồn), `test_commit_skipped_when_stop_arrives_before_commit` |
| `start=len(prefix)` -> `scheduler.enqueue` | đã đúng: chỉ có 1 call site (`asr/segmentation.py:106`) | `test_segmentation_enqueue_passes_start` (kiểm nguồn), `test_phase021_life_dedup.py` |

Giới hạn: 3 test wiring kiểm bằng `inspect`/stub, không chạy luồng ASR thật. Fragment còn lại do `final_path.py` tạo dùng `start` mặc định -1.

## 2. test_run_memory (3 fail -> 0 fail)
- Stub thêm "không " trước câu, bị luật phủ định mới từ chối. Đổi thành "Bản dịch: ".
- Luật mới từ chối vài câu (modality/negation/tense) vì stub không phải tiếng Việt thật. Test nay đếm số câu bị từ chối và đòi `llm_calls` lần lặp bằng đúng số đó. Luật production không đổi.
- `benchmarks/memory_core.persistent` gọi `approve()` sau `commit` (entry chưa verify chỉ ở session, không ghi đĩa). Artifact cũ trong `benchmarks/out/` giữ nguyên.

## 3. Full gate (một lần, sau mọi sửa)
| Lệnh | Exit | Kết quả |
|---|---|---|
| `uv sync --locked` | 0 | |
| compileall (danh sách AGENTS.md) | 0 | |
| `uv run --locked python -m pytest -q` | 0 | **248 passed**, 0 failed (trước sửa: 237 passed, 3 failed) |
| `git diff --check` | 0 | |
| file `.py` >200 dòng (ngoài `.venv`) | | không có |
| mạng trong `memory/ translation/ asr/ gui/` | | chỉ `translation/ollama.py` gọi `OLLAMA_URL=http://127.0.0.1:11434`, `trust_env=False`. Không có http khác |
| SQLite mặc định | | `memory_db_path=""` -> không tạo file: `test_default_config_creates_no_file` |
| `memory_enabled=False` | | `build_memory` trả None: `test_baseline_flag_disables_memory`, `test_memory_off_is_the_llm_only_baseline` |

## 4. Bằng chứng theo yêu cầu
| Yêu cầu | Test |
|---|---|
| Cache từ chối: đảo chủ ngữ, thêm/mất phủ định | `test_phase021_cache_quality.py::test_known_bad_pair_is_rejected`, `test_good_pair_is_accepted`, `test_phase021_cache_exchange.py::test_quality_failures_are_rejected_even_when_confirmed_verified` |
| Chỉ lưu đĩa entry đã verify (mặc định) | `test_unverified_commit_is_session_only_and_never_written`, `test_approve_persists_and_survives_restart`, `test_nothing_approves_automatically`, `test_legacy_unverified_rows_are_kept_on_disk_but_not_reused` |
| Dedup theo span giữ "very very" / "no no no" | `test_intentional_repeat_at_new_span_is_kept`, `test_repeat_without_caller_span_is_never_collapsed`, `test_same_span_queued_twice_is_one_job`, `test_stale_span_is_dropped` |
| Cancel tới speculative + reconcile | `test_speculative_llm_draft_never_committed_and_cancel_fenced`, `test_stop_during_reconcile_stream_emits_and_commits_nothing`, `test_reconcile_already_stopped_does_not_call_ollama` |
| Race invalidate/commit | `test_memory_commit_runs_under_the_scheduler_lock`, `test_invalidation_between_check_and_commit_cannot_commit`, `test_old_memory_generation_is_not_stored` |
| Ollama bị cắt token bị từ chối | `test_done_reason_length_is_rejected`, `test_eval_count_at_num_predict_is_rejected`, `test_non_stream_translate_rejects_length` |
| Stale không commit/hiện | `test_stop_mid_stream_commits_and_emits_nothing`, `test_stale_preview_is_not_applied_after_reset_clear_disable`, `test_closed_old_session_emits_nothing`, `test_late_event_from_old_session_ignored` |
| Speculative tra exact, không lưu draft | `test_speculative_exact_hit_skips_llm_and_is_draft`, `test_speculative_llm_draft_never_committed_and_cancel_fenced` |
| Mọi đường final qua memory engine, có phủ nguồn | `test_source_covered_rules`, `test_gap_with_matching_word_count_is_not_committed`, `test_complete_final_is_committed`, `test_mixed_generations_not_committed`, `test_exact_full_hit_used_before_fragments_and_not_recommitted`, `test_handle_final_*`, wiring tests ở mục 1 |
| Final VI cũ vào history, không đè live caption | `test_old_final_after_newer_partial_keeps_live_caption`, `test_subtitle_state_guard_against_older_segment` (stub window, không Qt thật) |
| Import có validation + fence; export/import theo scope | `test_import_with_ambiguous_unscoped_row_is_rejected`, `test_scope_must_match_text_kind`, `test_scoped_round_trip_hits_same_context_only`, `test_unscoped_round_trip`, `test_export_merges_persistent_and_session_without_duplicates` |

## 5. Replay (một lần, 35 s, `meeting_01.wav`)
Lệnh: `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --drain-s 15` -> exit 0. M1 Pro, AC, `translategemma:4b`, Ollama 0.40.14. Tôi chạy `ollama serve` và đã tắt sau đó. Artifact mới: `benchmarks/out/replay_20261130_141135_7b660496.jsonl`. Artifact cũ giữ nguyên.

Kiểm tra khách quan: `uv run --locked python -m benchmarks.replay_check <file>` (VI/EN word ratio <= 2.5 và không có cụm 4 từ trùng với final VI trước). Test: `tests/test_replay_check.py` (3).

| id | Ratio cũ | Ratio mới | Cũ | Mới |
|---|---|---|---|---|
| 3 | 3.43 | 1.29 | LEAK | ok |
| 4 | 3.92 | 1.38 | LEAK | ok |
| 6 | 4.09 | 1.55 | LEAK | ok |
| 7 | 6.17 | 1.42 | LEAK | ok |
| 1,2,5,8 | 1.09-1.62 | 1.09-1.62 | ok | ok |

Kết luận: **rò câu trước đã hết** trong lần chạy này (n=1, chưa lặp). Còn lỗi chất lượng khác, đọc bằng mắt: id 4 "cập nhật Vui lòng cung cấp tài liệu", id 6 "…trước nhé Chúng tôi đưa ra quyết định cuối cùng" (thiếu một phần), id 7 "hoàn thành hoàn thành". Đây là ghép fragment/dịch fragment, ngoài phạm vi 02.1, cần xử lý sau.

Cache lặp: một lần replay không lặp câu nên không đo hit. Phần lookup lặp được test bằng stub (`test_repeat_hits_and_calls_avoided`).

## 6. NOT RUN
- `run_memory` thật với Ollama sau luật cache mới (hit rate sẽ thấp hơn số Phase 02).
- Replay lần 2 / 15 phút soak, RSS/CPU/GPU, cold matrix, benchmark đầy đủ.
- BlackHole thật, routing, Qt thật, UI smoke.
- Review độc lập 02.1.

## 7. Blockers và giới hạn
- Không có blocker.
- Luật chất lượng cache là heuristic: từ chối quá tay, và vẫn có thể bỏ lọt.
- Kiểm tra queue-full còn ở hai chỗ (`asr/final_path.py`, `scheduler.enqueue`).
- `USE_CONTEXT=False` vẫn giữ.

## 8. Commit
"phase021: integration, wiring, gate, progress", đã push `origin/refactor/hybrid-translator` (sha ở báo cáo `work_report`).
