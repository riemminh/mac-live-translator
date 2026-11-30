# Phase 06 – M_baseline (chỉ đo, không sửa production)

Nhánh `refactor/hybrid-translator`, HEAD 3eff070. Máy: M1 Pro. Model: `translategemma:4b`, memory bật.
Kết quả **sơ bộ (n=1, 1 lần chạy warm)**. Không có số nào được ước lượng; thứ không thấy được ghi NOT MEASURED.

## Lần chạy
- Lệnh: `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav` (35 s, 8 câu, 1 pass).
- Raw: `benchmarks/out/replay_20261130_154135_eedc02d9.jsonl` (git-ignored). Exit 0, `errors=[]`, `dropped=0`.
- `ollama serve` do worker tự bật, đã tắt sau khi chạy (`pgrep ollama` rỗng). Chỉ một inference tại một thời điểm.
- Phân tích: `uv run --locked python -m benchmarks.phase06_baseline <jsonl>` (helper chỉ đọc file, test `tests/test_phase06_baseline.py`).
- Hits memory 0, LLM calls 12 (fragment). Nội dung fixture lặp lại chưa có nên không có hit.

## Số đo
Thời gian tính từ lúc segment bắt đầu (`seg.started`), trừ khi ghi khác.

| Chỉ số | Giá trị |
|---|---|
| Speech end → `english_final` | 0.75–1.05 s (đo bằng RMS fixture) |
| `english_final` → `vietnamese_final` | P50 0.60 s, max 0.71 s |
| Speech end → final VI | 1.19–1.75 s, trung vị ≈ 1.55 s |
| Final VI từ đầu segment | P50 4.38 s, max 5.39 s |
| First VI (draft speculative) | 1.22–2.81 s |
| First VI (fragment thật) | 3.12–4.04 s |
| Queue wait fragment (n=12) | P50 0.000 s, max 0.0002 s |
| Request LLM (fragment, n=12) | 0.38–0.71 s; `prompt_ms` 284–349 ms (11/12), 58 ms (1/12); `eval_ms` 180–357 ms |
| Translator bận | 6.59 s / 35.3 s (≈19%) |
| `translation_revision`, `vietnamese_cancelled`, reconcile | 0, 0, 0 |
| `audio_dropped` | 0 |

## Yêu cầu 2: từng câu hỏi
- **Draft/speculative bắt đầu vs hủy vs commit.** Quan sát được 13 luồng draft (gom theo khoảng trống >0.25 s giữa các `vietnamese_partial` speculative) so với 12 request fragment. Commit: 0 (draft không bao giờ ghi memory, `speculative_worker.py:6-7`). Số draft bị hủy giữa chừng: **NOT MEASURED** (không có event start/cancel). Đề xuất counter: `spec_started`, `spec_cancelled`, `spec_completed` trong `execute_speculative_job` và `cancel_speculative`.
- **Decode ASR trùng.** Có 22 `english_partial` và 8 `english_final`, nên ≥30 lần ra chữ. Số lần decode thật, thời gian mỗi lần, và số lần final dùng lại `seg.previous` (`segmentation.py:50`): **NOT MEASURED**. Đề xuất: emit `asr_decode {id, final, reused, ms, audio_s}` trong `decode()`. Không có `english_partial` nào lặp nguyên văn (repeats=0).
- **Request dịch trùng input hiệu dụng.** **NOT MEASURED** (log chỉ có số từ, không có text gửi LLM). Quan sát gián tiếp: draft và fragment cùng segment luôn khác text (ví dụ seg 3 draft "…fix the log." rồi fragment "…fix the login bug…"). Đề xuất: thêm `text_hash` vào `ollama_stats`/`trace ollama_request_start` và vào draft.
- **Queue age.** Fragment: P50 0, max 0.2 ms (job luôn đến lúc worker rảnh). Draft và reconcile: **NOT MEASURED** (`SpeculativeJob.created_at` có nhưng không emit).
- **First-VI và final.** Xem bảng. Draft ra trước fragment thật 0.93–2.68 s ở 8/8 segment (`first_frag_vi − first_spec_vi`: 1.23, 2.68, 0.97, 0.93, 2.33, 0.96, 1.90, 1.39).
- **Reconcile/final có đói trước draft?** Không có bằng chứng trong lần chạy này: queue wait fragment ≤0.2 ms, 0 reconcile job xảy ra (không có segment nào có biên rủi ro), nên **đường reconcile chưa được thử**. Theo code, `take_next` (`scheduler.py:34-52`) ưu tiên fragment > speculative > reconcile, và `enqueue` hủy draft (`scheduler.py:137`) nên draft không chặn fragment lâu; reconcile chỉ chạy khi `active_speaking` False (`scheduler.py:51`).
- **`Config.chunk_seconds` có hiệu lực không?** **Không.** `grep` chỉ thấy dùng ở `cli/legacy_workers.py:66` (CLI legacy). `gui/run_config.py:30` truyền 4.0 nhưng `asr/segmentation.py` không đọc. Cửa sổ ASR thật là hằng số: decode partial khi ≥0.75 s kể từ lần trước và ≥0.45 s âm mới (`segmentation.py:156-157`), cắt đuôi 7 s (`:55`, `:161`), biên cuối câu 0.55 s nếu partial kết thúc bằng `. ? !`, ngược lại 0.85 s (`:160`).
- **Revision event bị rớt?** 0 `translation_revision`, 0 `vietnamese_cancelled`, 0 audio drop trong lần chạy; không có gì để rớt. Việc `put_making_room` (queue UI đầy) có bỏ event không: **NOT MEASURED** (đề xuất counter `events_dropped` trong `pipeline/queueing.py`).

## Xếp hạng nút thắt
1. **Chờ biên câu + decode final**: speech end → `english_final` = 0.75–1.05 s. 5/8 segment (1,2,5,6,8) chờ ≈1.02–1.05 s vì partial cuối không kết thúc bằng dấu câu nên dùng biên 0.85 s; 3/8 (3,4,7 ≈0.75–0.81 s) dùng 0.55 s (`segmentation.py:160`). Phần này lớn nhất, độc lập với LLM.
2. **LLM request 0.38–0.71 s, ~một nửa là prompt eval** (`prompt_ms` 284–349 ms ở 11/12 request, chỉ 58 ms ở seg 4 fragment 2). System prompt + glossary (`ollama.py:93-98`) dài và gửi lại mỗi request. Nguyên nhân 58 ms (prefix cache hay prompt ngắn hơn) **NOT MEASURED**: `ollama_stats` không lưu `prompt_eval_count`.
3. **Fragment hóa không đáng kể về latency nhưng gây lỗi ghép.** Segment 1 fragment (1,2,5,8): `final_en→final_vi` 0.69, 0.64, 0.52, 0.71 (TB 0.64 s). Segment 2 fragment (3,4,6,7): 0.61, 0.38, 0.50, 0.56 (TB 0.51 s). Lợi ≈0.13 s (n=4 so 4). Cùng lúc seg 4, 6, 7 vẫn có lỗi ghép ("cập nhật Vui lòng…", thiếu ý, "hoàn thành hoàn thành"). Ngưỡng nằm ở `segmentation.py:92` (`len(pending) >= 4`).
- Không phải nút thắt (ở lần chạy này): queue wait (≈0), reconcile (không chạy), draft chặn fragment (không thấy), audio drop (0).
- Speculative dùng ≈ 13 luồng LLM thừa so với 12 request thật (số giây LLM của draft: NOT MEASURED). Chúng đổi GPU lấy first-VI sớm hơn 1–2 s; nên chỉ giữ nếu counter cho thấy không làm chậm fragment.

## Đề xuất (tối đa 3, theo thứ tự)
1. **`segmentation.py:160`: biên không dấu câu 0.85 → 0.65 s.** Bằng chứng: nút thắt 1. Lợi tối đa ≈0.2 s final latency ở 5/8 câu. Rủi ro: cắt giữa câu khi người nói ngập ngừng. Phải kiểm bằng fixture có ngắt nghỉ giữa câu trước khi nhận; chưa chạy.
2. **Thêm counter trước khi chỉnh tiếp** (không đổi hành vi): `prompt_eval_count` trong `ollama_stats`, `asr_decode {ms, reused}`, `spec_started/cancelled`, `text_hash`. Sau đó mới quyết định rút gọn system prompt (`ollama.py:93-98`) để giảm ~0.29 s prompt eval; cần benchmark chất lượng vì prompt là phần chống nhiễm lệnh.
3. **`segmentation.py:92`: nâng ngưỡng fragment (ví dụ 4 → 8 từ ổn định)** để chỉ câu dài mới tách fragment. Bằng chứng: lợi latency chỉ ≈0.13 s so với 3/4 câu ghép bị lỗi. Phù hợp "correctness before latency" của AGENTS.md. Cần replay xác nhận lỗi ghép giảm (n≥3).

## Giới hạn
- n=1; fixture 8 câu tổng hợp bằng `say`, không phải giọng người thật; chỉ một hardware config.
- Đo `speech end` bằng RMS ≥ 0.004 trên WAV (cùng ngưỡng `min_rms`), cộng 0.16 s offset `feed_start`.
- Đường reconcile chưa được thử (0 job).
- Không chạy benchmark 15 phút, không chạy full pytest (chỉ test của helper: 1 passed; `git diff --check` sạch).
- Cây làm việc có thay đổi chưa commit của worker khác (`memory/quality*.py`, `translation/reconcile.py`, `reconcile_stitch.py`, `tests/test_phase06_guards.py`) tại thời điểm chạy: replay dùng cây làm việc đó, nên nếu chúng đổi hành vi thì số đo không đúng HEAD 3eff070. Không file nào trong số đó do worker này sửa.
