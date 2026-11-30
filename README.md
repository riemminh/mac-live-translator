# Mac Live Translator

Phụ đề trực tiếp Anh → Việt cho cuộc gọi 1-1 trên Mac Apple Silicon. BlackHole 2ch → Whisper Small.en MLX → bộ nhớ Exact, Preloaded và Template → VietAI EnViT5 CT2 INT8 khi cần dịch. Engine dùng beam 1, intra threads 2, inter threads 1 và được làm nóng một lần mỗi tiến trình. Giao diện PySide6 có Focus, Mini, History, Memory và Debug.

## Cài đặt trên Mac

Cần macOS Apple Silicon, [uv](https://docs.astral.sh/uv/), và BlackHole 2ch cho capture. Lệnh cài đặt tải dependency và hai model đã ghim. Chạy ở thư mục gốc của repo.

```bash
uv python install 3.12
uv sync --locked
uv run --locked --group setup python -m mac_live_translator.setup_model --with-whisper
```

EnViT5 nằm ở `~/Library/Application Support/mac-live-translator/models/envit5-ct2-int8`. Whisper nằm trong Hugging Face cache. Có thể dùng `MAC_LIVE_TRANSLATOR_MODEL_DIR` hoặc cờ setup `--model-dir` để chuẩn bị một thư mục EnViT5 riêng. Runtime kiểm checksum của bốn file CT2 và hai file Whisper rồi nạp từ đĩa. PySide6 và các engine chạy local.

### Khôi phục model lỗi hoặc nâng cấp từ Phase 07

Thoát app. Chạy lại lệnh setup ở trên khi có Internet. Setup kiểm bản mới trước khi đổi thư mục đích và in vị trí backup nếu đã có bản cũ. Nếu cache Whisper bị lỗi, đặt `HF_HOME` mới cho cả setup và runtime để tải lại đầy đủ. Nếu checksum tiếp tục lệch, giữ nguyên bản backup và xem tên file lỗi in trong terminal.

Nếu còn bộ CT2 Phase 06.1/07 nguyên vẹn, có thể dựng manifest mới offline từ file sẵn có. Whisper phải có sẵn trong cache để chạy app.

```bash
model="$HOME/Library/Application Support/mac-live-translator/models/envit5-ct2-int8"
uv run --locked python -m mac_live_translator.setup_model --from-converted "$model"
```

Chỉ dùng bộ EnViT5 đúng revision. Checksum của cả tokenizer, vocabulary, config và weights phải khớp bản ghim. Lệnh giữ bản cũ trong thư mục backup.

## Audio routing và vận hành

1. Trong **Audio MIDI Setup**, tạo **Multi-Output Device** gồm tai nghe vật lý và **BlackHole 2ch**. Chọn cùng sample rate cho hai thiết bị. Bật drift correction cho thiết bị không làm clock chính.
2. Chọn Multi-Output Device làm đầu ra macOS và để ứng dụng họp dùng đầu ra hệ thống. Giữ mic cuộc họp là mic thật. Trong Settings của Translator, chọn **BlackHole 2ch** làm input và tai nghe vật lý làm output.
3. Mở app và bấm **Start** sau khi routing hợp lệ. Sau cuộc gọi, bấm **Stop** và khôi phục output macOS nếu cần.

```bash
uv run --locked --offline python ui.py
```

**Focus** hiển thị phụ đề đang dịch và câu vừa hoàn tất. **Mini** thu gọn cửa sổ, có thể ghim và điều chỉnh opacity. **History** tìm và sao chép câu đã hoàn tất. **Debug** mặc định đóng và hiển thị latency Whisper/CT2, backlog, hit rate, request stale/cancelled và RSS đỉnh khi có mẫu thật.

### Bộ nhớ và dữ liệu

Session và History giữ dữ liệu trong RAM theo phiên. Persistent Memory mặc định tắt mỗi lần mở app. Khi bật, chỉ các cặp câu đầy đủ được người dùng xác minh và chọn lưu mới vào SQLite. **Settings → Quản lý bộ nhớ** hỗ trợ tìm, sửa, xác minh, xóa và nhập/xuất JSON có xác nhận. Preloaded chỉ đọc và có thể được ghi đè bằng bản đã xác minh. Một bản session có thể ghi đè cách dịch persistent trong phiên hiện tại. Xóa tab Session chỉ xóa RAM. Nút **Xóa dữ liệu đã lưu** trong Settings xóa hẳn DB sau khi xác nhận.

DB mặc định ở `~/Library/Application Support/mac-live-translator/memory.db`. Export JSON là văn bản rõ. App không tự ghi transcript hoặc audio. Replay benchmark ghi sự kiện của fixture vào `benchmarks/out/` do lệnh benchmark được chạy rõ ràng.

### Chẩn đoán CLI và giọng nói tùy chọn

```bash
uv run --locked --offline python main.py --list-devices
uv run --locked --offline python main.py --monitor-input --input-device "BlackHole 2ch"
uv run --locked --offline python main.py --list-voices
uv run --locked --offline python main.py --test-voice --output-device "<tên tai nghe vật lý>"
```

Chế độ dịch CLI theo chunk vẫn hỗ trợ `--speak`, ví dụ `python main.py --input-device "BlackHole 2ch" --output-device "<tên tai nghe vật lý>" --speak` trong môi trường uv. Cần giọng tiếng Việt đã cài trong **System Settings → Accessibility → Read & Speak**, và tai nghe vật lý cho playback. Khi dùng `--speak`, chọn **BlackHole 2ch** làm đầu ra macOS rồi khôi phục output sau khi dừng. Dùng UI khi chỉ cần phụ đề ghép với audio gốc.

## Kiểm chứng và rollback

```bash
uv run --locked --offline python -m pytest -q
uv run --locked --offline python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --drain-s 4
```

Replay dùng PCM theo nhịp thời gian thật, bỏ qua capture BlackHole. Các kết quả Phase 08, giới hạn và file thay đổi nằm trong [integration gate](context/hybrid-translator/reports/phase08/INT_gate.md). Tiến độ và các số đo cũ nằm trong [progress tracker](context/hybrid-translator/07_PROGRESS.md).

Muốn hoàn tác source, dùng `git revert <commit-Phase-08>` trên nhánh làm việc hoặc tạo worktree tại `d2a22e4` để đối chiếu. Không reset hoặc xóa DB, model hay output benchmark. Nếu bản cũ cần manifest kiểu cũ, dùng model backup ở thư mục mà setup đã in ra. Sau rollback, chạy lại `uv sync --locked` theo lockfile của revision đó.
