# Repository engineering rules

## Product

Offline English → Vietnamese captions for 1-1 meetings on Apple Silicon, targeting M1 Pro with 16 GiB. BlackHole 2ch feeds Whisper Small.en MLX. Translation uses one warm VietAI EnViT5 CT2 INT8 instance with beam 1, intra threads 2 and inter threads 1. Hybrid lookup uses Exact, Preloaded and typed Template Memory. The PySide6 app exposes Focus, Mini, History, Memory and Debug. Model downloads are setup-only. Keep offline CLI device and macOS voice diagnostics working.

## Coding and privacy

- Simple → Correct → Maintainable → Optimize Later. Read the relevant source and reuse code and verified findings from `context/hybrid-translator/07_PROGRESS.md`. Preserve audio/ASR behavior. Check the import graph before deleting code.
- Use CPython 3.12 and `uv.lock`. Keep handwritten Python files within 200 physical lines. Use clear type annotations, small functions and dataclasses where appropriate.
- Keep inference offline. Persist translation memory only after explicit opt-in. Production persistence requires user verification. No automatic transcript or audio files. Preserve all user data, settings and model caches during source cleanup. Never print secrets.
- Work within the accepted phase on `refactor/hybrid-translator`. Stage files by name. Keep local user changes intact and wait for independent review before moving phases or merging.

## Testing

- Reuse existing tests. Cover critical changes and regressions in cache/SQLite integrity, privacy, stale revisions, cancel/stop/restart, and audio/ASR. Avoid duplicate coverage, trivial accessors and styling tests. Use local fixtures and stubs for model inference and hardware.
- Run targeted tests after each change group. At the final gate use a clean environment and run one full suite. Exclude virtual environments from scans and compile lists.

```bash
uv sync --locked
uv run --locked python -m compileall -q mac_live_translator benchmarks tests ui.py main.py live_pipeline.py
uv run --locked python -m pytest -q
git diff --check
```

## Benchmarks and reports

- Use `context/hybrid-translator/05_BENCHMARK.md` for metric definitions. Run one inference benchmark at a time. Reuse comparable baseline evidence and run soak only where required. Keep cold and warm results, and repeated and unseen input, separate. Use at least three warm runs for performance qualification and label single runs preliminary.
- Print progress and write partial output incrementally. Preserve raw artifacts in git-ignored `benchmarks/out/`. Use measured values and name the timing boundaries. Report unsupported or unrun checks as NOT RUN or BLOCKED with the reason.
- Update `07_PROGRESS.md` and the phase report with scope, files, commands, measured results, limitations and rollback. Hardware claims require an actual macOS run. Keep historical reports with their original provenance.
