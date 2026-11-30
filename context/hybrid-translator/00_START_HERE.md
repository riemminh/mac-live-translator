# Local Realtime Translator — Coding Agent Context

**Mục tiêu:** EN → VI local, phụ đề dễ đọc trong meeting 1-1, ưu tiên đúng nghĩa rồi mới giảm latency. MacBook M1 Pro, 16GB unified memory. Không cloud, không tự gợi ý trả lời cuộc họp. Python 3.12, uv, PySide6, BlackHole, Whisper MLX hiện tại.

**Baseline repo:** https://github.com/riemminh/mac-live-translator — `main`, HEAD `fcf33102a6878f55739e6f90eb31e4db97766f6d` tại lần kiểm tra cây thư mục. Nếu local HEAD khác, đọc diff và cập nhật audit; không giả định tên file hoặc reset thay đổi của user.

## Đọc theo thứ tự
1. `01_REVIEW.md`: review và quyết định kiến trúc.
2. `02_ARCHITECTURE.md`: hợp đồng engine, memory, streaming.
3. `03_UI_SPEC.md`: wireframe và hành vi.
4. `04_CLEANUP.md`: keep/refactor/delete theo dependency và phase.
5. `05_BENCHMARK.md`: benchmark và quality gate.
6. `06_AGENT_PROMPTS.md`: prompt implement/review/repair.
7. `phases/01...08`: mỗi file là một task độc lập, có gate.
8. `07_PROGRESS.md`: duy nhất một bảng trạng thái tiến độ, cập nhật sau mỗi task.

## Cách dùng
Copy cả thư mục này vào root repo, ví dụ `context/hybrid-translator/`. Tạo branch từ local HEAD sạch (`git status --short`, `git switch -c refactor/hybrid-translator` nếu branch chưa tồn tại). Không đụng main. Nếu có code chưa commit, giữ nguyên và báo user. Mở coding agent tại repo, paste prompt START trong `06_AGENT_PROMPTS.md`.

Chỉ làm **một phase mỗi lượt**. Sau implementation chạy test, ghi kết quả thật vào `07_PROGRESS.md`, dùng prompt REVIEW riêng để kiểm tra diff; chỉ chuyển phase khi PASS hoặc user chấp nhận giới hạn đã ghi. Không đánh dấu PASS cho test chưa chạy. Nếu thiếu hardware, status BLOCKED-HARDWARE, cho phép tiếp tục những phần độc lập nhưng không claim đạt mục tiêu latency.

## Quy tắc xuyên suốt
- Simple → Correct → Maintainable → Optimize Later; không framework mới, không agent/RAG/vector DB.
- Tuân thủ AGENTS.md: ≤200 dòng vật lý/file Python viết tay; giữ uv.lock đồng bộ. Yêu cầu mới cho phép và yêu cầu unit test. Phase 8 cập nhật AGENTS.md/README để bỏ mô tả cloud cũ; trước đó không tự xóa các guard đang dùng.
- Không ghi transcript meeting lên disk mặc định. Persistent translation memory chỉ explicit opt-in; preloaded data riêng, không lấy từ bộ benchmark held-out. Không log text mặc định.
- Không ép đổi ASR/model khi chưa có dữ liệu. Baseline luôn so sánh được.
- Không gửi dữ liệu sang mạng ngoài loopback khi chạy app; tải model lúc cài đặt là bước riêng.
- Chỉ dùng tính năng dịch khi được phép trong cuộc họp/đánh giá.
