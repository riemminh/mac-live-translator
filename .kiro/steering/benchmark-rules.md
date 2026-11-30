---
inclusion: always
---
# Benchmark Rules

Metric definitions, matrix and gate template: `context/hybrid-translator/05_BENCHMARK.md`.

- Target hardware: Apple M1 Pro, 16GB RAM.
- Run only one inference benchmark at a time across all workers.
- Preserve existing raw artifacts in `benchmarks/out/`. Never delete them.
- Compare using the same dataset and configuration.
- Separate cold and warm runs. Separate repeated and unseen inputs.
- Measure real latency, not simulated results.
- Benchmark only when relevant to the current phase. Do not run the 15-minute stress test in every phase.
- Reviewers reuse existing artifacts unless the code under test changed.
- Record unavailable measurements as NOT RUN with the reason.
- Never claim performance gains without evidence.

## Benchmark Execution Budget

- Default development benchmark: 1 warm run.
- Run 3+ warm runs only at final performance qualification.
- Reuse existing baseline artifacts when configuration and dataset are unchanged.
- Do not repeat expensive LLM baseline measurements unnecessarily.
- Print progress during benchmark execution.
- Save partial results incrementally.
- Never fabricate missing measurements.
- Label single-run results as preliminary.
