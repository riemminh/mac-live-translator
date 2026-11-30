# Final architecture and cleanup

## Active paths

```text
BlackHole 2ch → bounded audio queue → Whisper Small.en MLX → revisioned EN segments
  → fragment / speculative / reconciliation jobs
  → Exact / Preloaded / Template lookup → EnViT5 CT2 INT8 on miss
  → session-stamped events → Focus / Mini / History / Debug
```

- `ui.py` starts the PySide6 app. `SessionRunner` owns one capture lifecycle. Focus, Mini and History share generation-aware UI state. Stop cancels outstanding work and stale generations are fenced.
- `main.py` retains device list, input monitor, installed voice list, voice playback test, and the optional fixed-chunk CLI with macOS `say`. It uses the same local engine module. `live_pipeline.py` remains a local compatibility import.
- EnViT5 uses the pinned VietAI revision `840bc88104d5a4277af740eaedb024df8c3093e7`, CT2 INT8 CPU, beam 1, intra 2, inter 1 and one warm instance. Whisper uses the pinned Small.en snapshot `52a88bf6e98b114a210c21bb83e22d6e1505cb73`. The setup command can fetch both. Runtime verifies four CT2 files and the two required Whisper files locally.
- Memory View and live capture share the indexes. The SQLite writer owns the connection and serializes transactions. Persistent edits fence commits on entry and again on completion. Writes already queued ahead of the transaction run in FIFO order. SQLite commit precedes publication of the RAM index and removal of matching Session shadows. Session actions stay session-scoped unless the user explicitly selects durable storage. Physical database deletion stops the writer and preserves Session RAM. User-verified imports retain existing durable approvals, including approvals carried over from an old namespace.
- Debug aggregates actual Whisper decode events and CT2 batch events. ASR and CT2 distributions use bounded samples. Replay records peak process RSS and queue sample counts separately from caption timing.

## Dependency review

At baseline `d2a22e4`, static reachability from GUI, CLI, setup and live pipeline found the old translation shim through the CLI. The retired Copilot, Context Service, Knowledge and Meeting packages had no inbound imports from those entry points. Their remaining references were the old UI graph and the four root shims. Test-only legacy caption adapters were replaced in tests by equivalent checks against the active UI state.

| Removed from active tree | Evidence and replacement |
|---|---|
| `mac_live_translator/{copilot,context_service,knowledge,meeting}` and root Claude/knowledge/meeting shims | No active importers. Focus, History and Translation Memory own caption and history state. |
| Copilot/Understanding panels and workers, legacy translation/subtitle panels and adapters, unused cue helper | Old composition was unreachable. Active tests now use `UiState`. `HeaderBar`, Focus/Mini and History remain. |
| Runtime Ollama shim and historical loopback benchmark client | CLI now imports EnViT5. Retired benchmark entry points give a CLI error; historical parsers and fixtures remain. Retired experiment workers are available in Git history. |
| Direct `anthropic`, `fastapi`, `uvicorn`, `requests` requirements | No application code imports these clients. The lock still includes `requests` because the installed Hugging Face and tokenizer packages require it transitively. SoundDevice and SoundFile remain for diagnostics and voice. |
| Duplicate Kiro steering files | Current engineering rules are in `AGENTS.md`. Historical phase notes retain their original context. |

No benchmark JSONL, fixture, model directory, database or user setting was removed. Scratch environments and model downloads used paths under `/tmp`.

## Setup and rollback

See [README](../../../../README.md) for install, offline startup, audio routing and model recovery. A failed verification names the affected file. Setup stages and verifies the replacement before swapping it into place, and prints the backup path. To restore source, revert the Phase 08 commit on the feature branch or open a worktree at `d2a22e4` and sync its lockfile. Use the existing model backup with a Phase 07 worktree if it needs the old manifest. Keep the SQLite DB and artifacts in place.
