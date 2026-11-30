# Phase 07 integration gate

**PASS** cho gate Phase 07. Chờ independent review trên nhánh `refactor/hybrid-translator`. HEAD đầu vào `d3900da`. Ngày 2026-11-30.

## Phạm vi

- Settings → Quản lý bộ nhớ. Tab Session, Persistent và Preloaded có tìm EN/VI, lọc theo mức xác minh, số mục, nguồn, phạm vi và lượt dùng. Session/Persistent hỗ trợ sửa, xóa và xóa toàn bộ có xác nhận. JSON được đọc, ghi và kiểm tra schema trên luồng nền. Preloaded chỉ đọc và tạo bản ghi đè đã xác minh trong Session, hoặc lưu lâu dài khi người dùng chọn.
- Persistent mặc định tắt mỗi lần mở app. Các thao tác SQLite được tuần tự hóa trên writer. Index đổi sau khi ghi thành công. Xóa một bản đã xác minh cũng đánh dấu xóa các bản tương thích từ namespace cũ để lần mở sau không nạp lại. Nút trong Settings vẫn cho phép xóa hẳn DB sau khi xác nhận.
- Debug mặc định đóng. Đo Whisper inference, CT2 batch P50/P95, VI đầu/cuối, số batch theo loại job, hit rate theo lượt lookup, cache rejection, backlog, request outcome và RSS đỉnh của tiến trình live. Thời gian UI được tính tới lúc áp dụng vào state. Thiếu dữ liệu hoặc dưới ngưỡng percentile hiển thị N/A.
- Sửa revision fence cho final và incomplete đến trước partial. Kiểm SHA-256 model.bin theo manifest trong lần nạp model; warm-up hoàn tất trước khi engine sẵn sàng. Gemma inference runner cũ từ chối trước khi tạo output. Namespace hiện dùng revision EnViT5 đầy đủ. SQLite chỉ mang theo bản đã được người dùng xác minh từ namespace cũ. Import JSON từ model khác yêu cầu người dùng xác nhận lại các mục đã đánh dấu xác minh.
- Semantic **SKIPPED** theo phạm vi đã duyệt. Không đổi cấu hình model hay các đường xử lý audio.

## Kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| `uv sync --locked` | 0, chạy ngoài sandbox vì cache và SystemConfiguration của host bị hạn chế |
| `uv run --locked --no-sync python -m compileall -q mac_live_translator benchmarks tests ui.py main.py claude_client.py knowledge_store.py live_pipeline.py meeting_assistant.py meeting_context.py` | 0 |
| `uv run --locked --no-sync python -m pytest -q` | **831 passed**, 15.84 s. Chạy full suite một lần |
| Targeted sau chỉnh metadata benchmark | **23 passed** trong `test_common`, `test_replay_core`, `test_phase03_replay_check`, `test_phase05_replay_config` |
| `git diff --check`, giới hạn dòng Python | 0, không có file Python vượt 200 dòng |
| Cocoa smoke trên macOS 27.2.1, Qt/PySide6 6.12.0 | **28 PASS**, 0 FAIL. `benchmarks.ui_smoke` với replay bên dưới và hook tạm kiểm tra mở/đóng Memory View, opt-out, tìm Preloaded và quyền ghi đè. Ảnh tại `/tmp/mac-translator-phase07-smoke`. Lần thử đầu phát hiện callback trùng tên `QDialog.done`; đã sửa và thêm regression test. |

Unit tests dùng DB tạm để kiểm tra việc tra cứu khi SQLite khóa ghi, edit/delete qua restart, import khác model, opt-out, checksum, chốt revision và metric contracts. Smoke dùng thiết bị mà macOS liệt kê và replay event theo thời gian ghi.

## Audio replay

Một pass fixture khoảng 35 giây trên M1 Pro 16 GiB, ARM64 Python 3.12.12, AC. Lệnh `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --passes 1`. MLX cần quyền truy cập Metal nên replay chạy ngoài sandbox. Kết quả **PRELIMINARY**, n=1 workload. EnViT5 CT2 INT8 rev `840bc88`, beam 1, intra 2, inter 1, một lần load. Raw git-ignored `benchmarks/out/replay_20261130_163935_bc7e26c1.jsonl`.

| Chỉ số lấy từ event thô | n | P50 | P95 |
|---|---:|---:|---:|
| Whisper inference | 30 | 194.47 ms | 232.66 ms |
| CT2 batch | 25 | 125.69 ms | 187.21 ms |
| VI đầu nhận ở fragment, từ mốc onset | 8 | 3.87 s | 4.56 s |
| VI cuối, từ mốc onset | 8 | 3.87 s | 4.90 s |

- CT2 gọi 25 lần, gồm 9 fragment, 16 speculative, 0 reconciliation trong fixture này. 33 lookup miss và 0 lần từ chối trong 16 lần thử commit cache.
- `benchmarks.replay_check` exit 0. 8 EN final và 8 VI final. Không có duplicate, thiếu bản dịch, sai thứ tự, incomplete, skip hay leak theo bộ kiểm tra.
- Replay được bắt đầu trước khi đổi summary. Dòng summary cũ trong artifact đếm `ollama_stats` nên in 0, trong khi 25 event `engine_inference` có mặt trong raw. Đã chạy lại hàm summary mới trên raw, xác nhận 25. Metadata lần chạy đó còn lấy `ollama --version` từ helper môi trường. Đã bỏ lời gọi metadata này và chạy targeted tests. Inference chạy Whisper MLX và EnViT5.
- **NOT RUN** trong Phase 07 gồm route capture BlackHole thực tế, meeting thật, 15 phút soak, tải/chuyển đổi lại model, và đo riêng reconciliation/peak RSS trong replay. Reconciliation dùng chung điểm đo CT2; check loại job được test bằng event fixture.

## Giới hạn và bàn giao

Hit count SQLite trong UI gồm số đang quan sát được trong index cộng với giá trị có sẵn khi nạp. Số tăng trong RAM không được ghi định kỳ xuống SQLite. Cancelled/stale ở Debug thuộc request chạm đường engine. Job bị gỡ trước khi gọi engine nằm ngoài phép đếm đó. CT2 batch đang chạy vẫn hoàn tất trước khi loại kết quả stale.

Kiểm tra diff hoàn tất ở integration gate. Giữ thay đổi local trong `AGENTS.md` ngoài commit. Rollback bằng `git revert` commit Phase 07. Dừng trước Phase 08 để independent review.
