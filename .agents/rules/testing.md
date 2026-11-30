---
trigger: model_decision
description: Testing rules, regression coverage scope, and required verification commands for mac-live-translator.
---

# Testing

- Reuse existing tests. Cover critical changes and regressions in cache/SQLite integrity, privacy, stale revisions, cancel/stop/restart, and audio/ASR. Avoid duplicate coverage, trivial accessors and styling tests. Use local fixtures and stubs for model inference and hardware.
- Run targeted tests after each change group. At the final gate use a clean environment and run one full suite. Exclude virtual environments from scans and compile lists.

```bash
uv sync --locked
uv run --locked python -m compileall -q mac_live_translator benchmarks tests ui.py main.py live_pipeline.py
uv run --locked python -m pytest -q
git diff --check
```
