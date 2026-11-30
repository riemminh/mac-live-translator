# Phase 06.1 INT gate: EnViT5 CT2 INT8 thay TranslateGemma/Ollama

Integration owner, nhánh `refactor/hybrid-translator`, M1 Pro, AC, 2026-11-30. HEAD trước INT `8e5f907` (E1 `4376291`..`acc24bb`, E2 `a4112ad`, E3 `8e5f907`). Ollama KHÔNG chạy trong gate (`pgrep -l ollama` rỗng trước replay).

## 1. Housekeeping (commit `acd483b`)
- Commit hai test đã xóa: `tests/test_lifecycle_ollama.py`, `tests/test_phase021_life_ollama.py`.
- `mac_live_translator/translation/reconcile_job.py`: import đổi từ `translation.ollama` sang `translation.envit5` (1 dòng). `pipeline/live.py` đã dùng envit5 từ E3.
- `mac_live_translator/translation/ollama.py`: thêm 1 dòng comment `# legacy`. Shim giữ cho `cli/legacy_*.py`, `benchmarks/run_text|run_memory|run_phase04|fastmodel_gemma.py` và 2 test cũ.
- Đường chạy app không import tên Ollama và không gọi `localhost:11434`. `11434` chỉ còn ở `benchmarks/common.py` và `benchmarks/ollama_ctl.py` (benchmark cũ). Tên sự kiện `ollama_stats` giữ nguyên (cố ý).

## 2. Replay end-to-end không Ollama (PRELIMINARY, n=1)
Lệnh: `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --passes 2` (memory ON, 2 pass). Exit 0, 126 s. Raw: `benchmarks/out/replay_20261130_162340_72ef87bf.jsonl` (git-ignored). Engine `envit5-ct2-int8` rev `840bc88`, beam 1, intra 2, inter 1. `engine_loads` = 1.

| Chỉ số | Phase 06 INT (Gemma, pass 1) | Phase 06.1 (EnViT5, pass 1 = 8 câu LLM) |
|---|---|---|
| Final VI từ đầu câu P50 / max | 4.46 / 5.50 s | 3.77 / 4.90 s (8 câu pass 1); 3.74 / 4.90 s (16 câu) |
| english_final -> vietnamese_final P50 / max | 0.73 / 0.89 s | 0.11 / 0.19 s (16 câu) |
| translator_busy | 6.13 s | 1.39 s (cả 2 pass) |
| Số lần gọi engine | 9 | 9 |
| Memory | 0 hit (1 pass) | pass 2: 8/8 `session_exact` (memory), 0 lần gọi engine |

- Whisper decode (`asr_decode`, 60 lần): P50 185 ms, max 309 ms; 16 final: P50 203 ms, max 214 ms. Không có số Whisper của Phase 06 cùng định nghĩa để so sánh trực tiếp (Phase 06 chỉ ghi đếm 30 lần).
- Peak RSS cả tiến trình replay (Whisper + EnViT5 + memory): 1,042,382,848 B (~994 MiB, `/usr/bin/time -l`). Engine nạp + warm riêng (tiến trình riêng, file đã cache): 0.35 s, RSS ~400 MB. Số 0.35 s là nạp nóng, KHÔNG phải lần đầu sau khởi động máy.
- First VI (fragment): 3.25-4.84 s từ đầu câu. "Từ lúc hết câu nói": fixture không ghi mốc speech end riêng, nên số đo thay thế là final_en -> final_vi ở trên (độ trễ dịch sau khi có final EN). NOT MEASURED: mốc speech end tuyệt đối.
- Thiếu bản dịch 0; final incomplete 0; leak 0; trùng/sai thứ tự 0 (`benchmarks.replay_check`: OK, 16 EN final, 16 VI final).
- Lỗi ghép: không có câu bị ghép/cụt/lặp. Chất lượng dịch: id 3 "sửa chữa đăng nhập lỗi mà khách hàng báo cáo tuần trước" sai trật tự thuật ngữ IT (đã được user chấp nhận, không có glossary). Không có người bản ngữ duyệt.

**Quy kết trung thực:** Phần chênh latency nằm ở bước dịch: final_en -> final_vi giảm 0.73 -> 0.11 s và translator_busy 6.13 -> 1.39 s; mỗi lần dịch ~170 ms (`eval_ms`). Phần final VI từ đầu câu (4.46 -> 3.77 s, -0.69 s) khớp với mức giảm bước dịch ở các câu cuối, nhưng đây là 1 lần chạy mỗi bên, hai lần chạy khác code (Q/L3 vs E1-E3) và không có phương sai. Không tuyên bố tăng tốc tổng thể. Đa phần độ trễ còn lại (3.2-4.8 s) là thời gian chờ ASR/segmentation, không phải engine.

## 3. Lifecycle
`uv run --locked python -m pytest -q tests/test_phase061_runtime.py tests/test_lifecycle*.py`: 34 passed (Start, Stop, Start/Stop/Start không nạp lại engine, cancel). `benchmarks.ui_smoke` với sự kiện ghi lại của replay trên: 25 PASS, 0 FAIL (Qt cocoa thật, screenshot ở `/tmp/uismoke061`, không commit). Hardware: BlackHole/âm thanh thật, meeting thật, 15 phút soak: NOT RUN.

## 4. Fresh-setup
- `uv run --locked --group setup python -m mac_live_translator.setup_model --help`: exit 0 (uv cài thêm 3 gói của group setup vào `.venv`, đúng theo lock).
- Đọc code: revision ghim `ENVIT5_REVISION`; `snapshot_download(..., revision=pin, allow_patterns=json/spiece/pytorch_model.bin)` không lấy `*.py`; `torch.load` bị ép `weights_only=True` và dừng nếu torch không hỗ trợ; `trust_remote_code=False`; `--from-converted` kiểm sha256 `aa117dc0...`; manifest ghi sha256. Chỉ lệnh setup chạm mạng. Runtime: `check_model_dir` chỉ đọc file local, Whisper dùng `local_files_only=True`; không có `requests/urllib/httpx` trong app.
- Tải đầy đủ 1.1 GB và chuyển đổi: NOT RUN (đường tải mới chưa kiểm chứng; chỉ kiểm bằng đọc code).
- mlx-whisper sau huggingface-hub 0.36.2: replay ở mục 2 chạy Whisper thật (60 decode) -> hoạt động.
- Không có cloud call trong app: grep chỉ thấy `anthropic` trong `copilot/client.py` (legacy Copilot, được phép) và `huggingface_hub` ở setup/whisper cache local.

## 5. Gate đầy đủ (chạy 1 lần, sau `acd483b`)
| Lệnh | Kết quả |
|---|---|
| `uv sync --locked` | exit 0 |
| compileall (danh sách AGENTS.md) | exit 0 |
| `uv run --locked python -m pytest -q` | 821 passed, 0 failed |
| `git diff --check` | exit 0 |
| file `.py` > 200 dòng (`git ls-files '*.py'`) | không có |
Không sửa test nào.

## 6. Cleanup `translategemma:4b` (sau khi gate xanh và push `c2131d4`)
- `ollama list` trước: chỉ có `translategemma:4b  c49d986b0764  3.3 GB  3 weeks ago` (không model khác). Tự bật `ollama serve` (pid 14980), tắt đúng tiến trình đó sau đó; `pgrep -l ollama` rỗng.
- `ollama stop translategemma:4b` exit 0; `ollama rm translategemma:4b` exit 0 ("deleted").
- `ollama list` sau: rỗng. Không model nào khác bị xóa; không đụng file ngoài Ollama store.

## Giới hạn
EnViT5 dịch sai/lệch thuật ngữ IT (user chấp nhận, chưa có glossary); chưa có người bản ngữ duyệt; đường tải model mới NOT RUN; một lời gọi CT2 không hủy được nên Stop/cancel có thể chờ hết thời gian chạy của lời gọi đó (~vài trăm ms); `user_verified` mang sang giữa các engine; tên sự kiện `ollama_stats` giữ nguyên; replay n=1 PRELIMINARY.
