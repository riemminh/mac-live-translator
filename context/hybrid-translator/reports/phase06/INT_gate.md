# Phase 06 INT gate

Integration owner, branch `refactor/hybrid-translator`, HEAD trước INT `d9b09b1`, 2026-11-30. M1 Pro, AC, `translategemma:4b`, Ollama 0.40.14 (tự bật, tắt sau replay).

## 1. Replay so sánh (PRELIMINARY, n=1)

Lệnh giống M_baseline: `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav` (35 s, 8 câu, memory bật, 1 pass).
Raw mới: `benchmarks/out/replay_20261130_155246_e3a5a2b4.jsonl` (git-ignored). Baseline: `replay_20261130_154135_eedc02d9.jsonl`. Phân tích: `python -m benchmarks.phase06_baseline`. Exit 0, 9 LLM call, 0 hit.

**Cảnh báo quy kết:** baseline (cc8d804) chạy khi guard Q chưa commit; bản mới có guard Q và L3 (MIN_FRAGMENT_WORDS 4->8) cùng lúc. Thay đổi latency hay chất lượng KHÔNG quy riêng cho L3 được. Một lần chạy, chưa có phương sai.

| Chỉ số | Baseline | Mới |
|---|---|---|
| Final VI từ đầu câu P50 / max | 4.38 / 5.39 s | 4.46 / 5.50 s |
| english_final -> vietnamese_final P50 / max | 0.60 / 0.71 s | 0.73 / 0.89 s |
| First VI (fragment) range | 3.12-4.04 s | 3.55-5.13 s |
| Fragment request | 12 | 9 (1 câu id 3 còn tách fragment ngoài chuỗi spec) |
| translator_busy | 6.59 s | 6.13 s |
| Queue wait fragment max | ~0 | 0.5 ms |
| revision / cancel / reconcile / dropped | 0 | 0 |
| Câu thiếu bản dịch | 0 | 0 (8/8 final) |

Lỗi ghép (VI):
- id 4 (ghép "Vui lòng cung cấp"): hết. id 6 (cụt/ghép "nhé Chúng tôi"): hết. id 7 ("hoàn thành hoàn thành"): hết.
- id 3: baseline "khắc phục Lỗi đăng nhập mà..." (viết hoa giữa câu); mới "khắc phục lỗi đăng nhập. lỗi mà khách hàng..." (lặp cụm, dấu chấm giữa câu). Lỗi ghép vẫn còn ở 1/8 câu. Chưa sửa (ngoài phạm vi).
- Cờ "incomplete" (guard Q): 2/8 final mới bị đánh dấu: id 1 "tense added", id 8 "tense lost". Bản dịch của cả hai đúng. Tiếng Việt không chia thì, nên đây là nghi báo sai (false positive) của guard Q. Baseline không có sự kiện này. Chưa sửa, ghi là hạn chế.

Bộ đếm mới (chỉ có ở bản mới, baseline không có): `spec_completed` 16, `spec_cancelled` 0 (không có trace), `asr_decode` 30, `events_dropped` 0 (không có trace), `stale_discarded` 0 (không có trace). Không đo được: số `spec_started`/committed riêng, thời lượng Whisper tổng.

**Quyết định L3:** giữ MIN_FRAGMENT_WORDS = 8. Không có câu thiếu bản dịch. Latency tăng +0.08 s P50 và +0.11 s max, trong sai số của n=1 và chưa quy được cho L3. Độ chính xác tốt hơn ở 3/3 câu lỗi ghép đã biết. Không tạo commit hoàn tác. Cần n>=3 trước khi nói về tốc độ.

## 2. Fuzzy

SKIPPED. Chưa có đường tương đương an toàn được chứng minh. Chỉ giống nhau về độ tương đồng không bao giờ tái dùng bản dịch. Không cài đặt.

## 3. Gate đầy đủ (chạy 1 lần)

| Lệnh | Kết quả |
|---|---|
| `uv sync --locked` | exit 0 |
| `compileall -q` (danh sách AGENTS.md) | exit 0 |
| `uv run --locked python -m pytest -q` | **799 passed**, 0 fail |
| `git diff --check` | exit 0 |
| File .py > 200 dòng (`git ls-files '*.py'`) | không có |
| Cloud call trong code app | Không. `translation/ollama.py` chỉ gọi Ollama loopback. `mac_live_translator/copilot/client.py` import `anthropic` là code legacy (giữ tới Phase 08, không nằm trong đường dịch) |

Không test nào hỏng, không sửa code.

## 4. Chưa đo / NOT RUN
- Meeting thật, Teams, Qt UI thật, 15 phút soak: NOT RUN.
- Whisper chậm +68% khi Gemma chạy cùng (n=6): chưa đo dài hơn.
- Replay n>=3 để nói về tốc độ hoặc phương sai: NOT RUN.
- Review tiếng Việt của người bản ngữ: chưa có.
