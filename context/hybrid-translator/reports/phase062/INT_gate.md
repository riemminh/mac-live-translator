# Phase 06.2 INT gate

Branch `refactor/hybrid-translator`. Before = `8975ee4` (git worktree under /tmp, removed after). After = `4e7068c`. Same command both: `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --memory on --passes 1`. EnViT5 CT2 INT8, no Ollama, one process at a time, n=1 each, **PRELIMINARY**. Raw logs (git-ignored): before `benchmarks/out/replay_20261202_102549_3f24c7ad.jsonl` (in the removed worktree; copy in /tmp/before.jsonl, may be gone), after `benchmarks/out/replay_20261202_102423_05a37674.jsonl`. Metrics: `benchmarks/phase062_metrics.py` plus a small inline script for duplicates and EN-to-VI.

## Latency (seconds unless noted)
| Metric | Before | After |
|---|---|---|
| First VI from onset P50 | 2.01 | 1.49 |
| Onset to final VI P50 | 3.84 | 3.85 |
| Voiced end to final VI P50 / max | 0.96 / 1.23 | 0.94 / 1.21 |
| EN final to VI final P50 / max | 0.17 / 0.20 | 0.19 / 0.21 |
| Whisper decodes (count) | 30 | 39 |
| Whisper decode P50 / mean ms | 193 / 199 | 192 / 193 |
| Whisper busy total s | 5.97 | 7.53 |
| EnViT5 calls total (speculative / "fragment" label) | 25 (16 / 9) | 32 (23 / 9) |
| VI partials (duplicates of previous partial) | 50 (25, 50%) | 29 (0) |
| spec_cancelled | 0 | 1 |
| Peak RSS (`/usr/bin/time -l`, whole run) | 850 MiB | 983 MiB |
| Cuts natural / forced | 8 / 0 | 8 / 0 |

- "fragment" is the job label in the log for the one-call-per-final request (9 in both). The log has no separate "final" label, so the draft/fragment/final split is NOT MEASURED beyond these labels.
- `caption_applied`: 0 events in both replays. The replay path does not log it (SessionLogger does). Visible-caption changes vs draft emissions: NOT MEASURED.
- Gains seen: first VI earlier by about 0.5 s and no duplicate partials. Not changed: final latency (within n=1 noise). More Whisper decodes (+9) and more EnViT5 calls (+7) are the cost of the 0.5 s decode interval and 0.5 s min audio. RSS +133 MiB: single run, cause not isolated (note: before ran in a fresh worktree venv).
- Attribution: A (partials/finals), B (logging), C (ASR timing) landed together. Duplicate drop is A. First-VI gain is likely C (C report showed the same in its own ablation). Not separable in this run.

## Translation quality (same 8 EN finals both runs; VI differs only in id 3)
| id | EN | VI before | VI after |
|---|---|---|---|
| 1 | Good morning, thanks for joining the call today. | same | Chào buổi sáng, cảm ơn đã tham gia cuộc gọi hôm nay. |
| 2 | I want to walk through the plan for the next release. | same | Tôi muốn xem qua kế hoạch cho lần phát hành tiếp theo. |
| 3 | The first task is to fix the login bug that customers reported last week. | Nhiệm vụ đầu tiên là sửa chữa đăng nhập lỗi mà khách hàng báo cáo tuần trước. | Nhiệm vụ đầu tiên là sửa lỗi đăng nhập mà khách hàng báo cáo vào tuần trước. |
| 4 | After that, we will update the documentation and share it with the team. | same | Sau đó, chúng tôi sẽ cập nhật tài liệu và chia sẻ nó với đội. |
| 5 | Do you have any questions about the schedule? | same | Anh có thắc mắc gì về lịch trình không? |
| 6 | Let us review the budget before we make a final decision. | same | Hãy xem lại ngân sách trước khi đưa ra quyết định cuối cùng. |
| 7 | I think we can finish the testing by the end of Friday. | same | Tôi nghĩ chúng ta có thể hoàn thành thử nghiệm vào cuối ngày thứ sáu. |
| 8 | Thank you, that is all I had for today. | same | Cảm ơn, đó là tất cả những gì tôi có cho ngày hôm nay. |

(Rows 1,2,4-8 are identical before and after; shown once.) Id 3: before has the word order "đăng nhập lỗi" (wrong), after "lỗi đăng nhập" (right). Cause unknown: n=1, the draft/final input path changed in A. Incomplete finals: 0 / 0. Stitched, missing or duplicated text: none / none (86 of 86 reference words, 8 of 8 VI). Boundaries: before not logged; after 8 natural, 0 forced. The fixture is clean TTS with 1.2 s gaps, so it cannot show forced-cut or two-sentence behavior; those are covered only by C's `pauses` fixture and unit tests.

## Replay-log checks (code terms, old log not copied into the repo)
- Old log `session_20261201_120620_s1.jsonl` stays untracked, not committed. Its problems map to code and tests: repeated VI partial, now 0 of 29 on replay (was 25 of 50 in the before run); PMs guard in `tests/test_phase062_correctness.py`; one-call full-sentence final; job id on job events.
- Task 3: `boundary` already reaches `english_final` (commit `4e7068c`, `asr/final_path.py`, test in `tests/test_phase062_segmentation.py`). Confirmed in replay: 8 of 8 finals carry `natural`. No new change needed.
- Task 4: `session_end` last line is covered by `tests/test_session_logger_end.py` (stop, restart in a new file). A real replay with SessionLogger: NOT RUN (the replay tool does not use the logger).

## Gate
| Command | Result |
|---|---|
| `uv sync --locked` | exit 0 |
| compileall (AGENTS.md list) | exit 0 |
| `uv run --locked python -m pytest -q` | 858 passed |
| `git diff --check` | exit 0 |
| `.py` over 200 lines in `git ls-files` | none |
| cloud call grep (http, requests, httpx, urllib.request, openai, anthropic) in `mac_live_translator` | no match |

NOT RUN: soak, real meeting audio, BlackHole live capture, SessionLogger real replay. Rollback: `git revert` of ba2972c..4e7068c and this commit.
