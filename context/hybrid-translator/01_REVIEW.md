# Review & quyết định thiết kế

## Evidence từ source hiện tại
Đây là review có trọng tâm từ cây repo và các module pipeline/UI/translation đã đọc, không phải audit mọi dòng code hay benchmark Mac. Link baseline: https://github.com/riemminh/mac-live-translator/tree/fcf33102a6878f55739e6f90eb31e4db97766f6d

| File | Quan sát | Hướng xử lý |
|---|---|---|
| `pipeline/live.py` | Capture 20ms, queue 400 blocks (~8s audio), warm Whisper/Ollama trước capture, hai worker. | Giữ capture/routing; warm theo engine được chọn; đo backlog theo thời gian, không tăng queue tùy tiện. |
| `asr/segmentation.py` | Decode cửa sổ tích lũy tới 7s, interval 0.75s, stable prefix dựa 2 hypotheses, silence 0.55/0.85s. | Giữ baseline; instrument rồi mới thử tune; latency ASR + chờ lời nói không thể bỏ bằng cache. |
| `translation/scheduler.py` | Priority high fragments, speculative, low reconciliation; `invalidate_from` hủy speculative ngay cả khi prefix còn hợp lệ. | Đo cancellation churn; dedup theo revision và effective input; chỉ hủy khi lỗi thời. |
| `translation/worker.py` | Một consumer, reconciliation chỉ lấy khi không active_speaking; low job chờ có thể busy-spin. | Condition wait khi không có job runnable; bảo vệ final delivery. Không thêm worker GPU bừa bãi. |
| `translation/worker_jobs.py` | Fragment tạo cancel event riêng không liên kết stop; reconcile gọi sync `translate`. | Hủy theo session/revision; không emit/commit stale kể cả backend không hủy được. |
| `translation/ollama.py` | Loopback, stream, timeout read 45s, keep_alive 10m; tạo Session mỗi request; kiểm tra output cơ bản. | Giữ adapter baseline; đo prompt/load/eval; kiểm tra stream cancellation/EOF; không coi check format là semantic proof. |
| `translation/speculative_worker.py` | Draft không có `latency` trong payload; có thể bị UI ghi 0. | Dùng timestamp monotonic của segment; không biến missing thành zero. |
| `translation/reconcile.py` | Ghép fragment, selective reconcile; có nhánh final hóa khi fragment đã xong. | Một đường finalize duy nhất hoặc invariant tương đương; không persist ghép sai ngữ nghĩa. Test cả race. |
| `translation/policy.py` | `FILLER_WORDS` gồm yes/yeah/okay/right; câu trả lời ngắn có thể bị ẩn. | Phân biệt backchannel với câu xác nhận thật; không bỏ 'Yes.', 'No.', 'Okay.' khi đứng riêng. |
| `gui/window.py` | Dashboard 1260×820, min 960×640, splitter 55/45, queue drain mỗi 50ms; khởi tạo cloud/context ngay cả khi chưa dùng. | Focus-first, bỏ cloud composition sau khi migration, giới hạn drain và coalesce partial. |
| `gui/translation_panel.py` | Default page là Understanding, không phải subtitle. | Focus là default. |
| `gui/translation_events.py` | `current_id` dùng chung EN/VI, final cũ có thể đè live mới; setPlainText toàn history; status lỗi có thể bị stopped ghi đè. | Model theo segment/revision, incremental history, lỗi visible, session generation. |
| `gui/subtitle_state.py` | Cues 75 chars, partial prefix có thể được đưa vào recent confirmed; EN chỉ lấy 16 từ cuối. | Không coi provisional là confirmed; full text trong history; ghép EN/VI đúng ID. |
| `gui/top_bar.py` | 2 combo dài, status ẩn, latency pill có thể không được cập nhật. | Settings riêng; status/metrics chính xác, không hardcode. |
| `audio/routing.py`, `cli/commands.py` | GUI text mode cần system Multi-Output; physical output khác BlackHole. CLI vẫn dùng legacy TTS. | Giữ routing/device diagnostics. Không xóa TTS trước khi quyết định scope CLI. |

## Quyết định
- LLM hiện tại là baseline/fallback. Fast Model (OPUS-MT EN-VI / CT2 INT8) là ứng viên cần kiểm tra model/tokenizer/license/macOS arm64 wheel Python 3.12, không cam kết <300ms. Nếu chất lượng không đạt, không làm default; cân nhắc model dịch chuyên dụng MLX nhỏ đã xác minh.
- Exact cache không tự bảo đảm đúng nghĩa: context, fragment/full sentence, glossary, version, negation và punctuation phải được xem xét. Dữ liệu chưa user-verified chỉ là model-generated, không tự nâng cấp thành verified.
- Template có typed slots, curated và giới hạn. Không học template tùy tiện từ transcript. Fuzzy/semantic chỉ tìm candidates; default không reuse câu khác nghĩa. Nếu không có chứng minh an toàn, dịch mới.
- Semantic retrieval chưa cần: chỉ làm khi exact/template đủ tốt và benchmark có lợi. Không embedding/vector DB chỉ để đẹp kiến trúc.
- Ưu tiên fix lifecycle sớm, nếu không cache có thể persist stale result. UI basic làm sớm; cleanup sau khi replacement pass.
- Target chỉ translation + history + memory + settings + debug. Không cần Claude, FastAPI, knowledge retrieval, auto-summary. Việc gỡ là đề xuất thiết kế theo scope offline mới; có thể giữ chúng ở git history/branch cũ.

## Khi nào không nên dùng Hybrid?
Nếu cuộc họp hoàn toàn mới và ít lặp, exact/template hit rate có thể thấp. Hybrid không tự giảm ASR latency, fuzzy/embedding còn có thể tăng latency miss. Báo cold/empty/unseen riêng. Không chọn model bằng tốc độ token/s đơn thuần.
