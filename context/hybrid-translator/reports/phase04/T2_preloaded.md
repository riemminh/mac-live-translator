# P04-T2 Preloaded curated phrases

Status: DONE. Branch refactor/hybrid-translator (started at 49d0934, a descendant of d2be8c8). Commit: see end of file.

## API (`mac_live_translator/preloaded`)
```python
load_preloaded(domains: frozenset[str] | None = None, data_dir: Path | None = None) -> PreloadedSet
PreloadedSet(version: str, entries: tuple[PackEntry, ...], domains: tuple[str, ...], duplicates: tuple[str, ...])
PreloadedSet.lookup(text: str) -> PreloadedHit | None      # PreloadedHit(vi, domain, pack_version)
PreloadedSet.to_entry(e: PackEntry, model: str, policy=POLICY_VERSION) -> memory.entry.Entry
PackEntry(en, vi, domain, pack_version)  # en already memory.normalize()d
PreloadedError(ValueError)                # message names pack file + entry index + reason
```
- `domains=None` loads every pack found; a set loads only those (a disabled pack is not even validated). Unknown domain raises.
- `version` = `preloaded-v1:daily=1,interview=1,software=1,workplace=1` (sorted, only enabled domains, `...:none` if empty). Use it in the cache-policy namespace: it changes on a domain toggle or a pack_version bump.

## Mapping to memory levels (for T3)
Curated = `GUARD_CHECKED` (rank 2), scope `"*"` (`CURATED_SCOPE`), origin `"preloaded"`, kind `"full"`. `to_entry` builds it. With `entry.replaces`: preloaded cannot replace `user_verified`; a `user_verified` entry replaces it; a model_generated write (rank 1) does not replace it; equal rank keeps the first write. No new level needed. T3 must insert preloaded entries into the session/lookup path before LLM, and must never write them to the persistent store as user_verified.

## Lookup policy
Exact on `normalize()`: whitespace collapsed; case and punctuation kept. `Thank you very much.` hits; `Thank you very much!`, lowercase and partial text miss and go to the LLM. Shortcut: no punctuation folding; upgrade only with evidence that Whisper punctuation varies and a faithfulness check.

## Data (`preloaded/data/*.json`: schema_version 1, pack_version 1)
| domain | entries |
|---|---|
| daily | 46 |
| interview | 44 |
| workplace | 46 |
| software | 49 |
| total | 185 (0 duplicates) |

Entry: `en, vi, context_independent: true, provenance: "curated", source: "authored-by-project"`. All text authored for this project.

## Load-time validation
Schema/version/domain (lowercase id = file name), non-empty, provenance `curated`, source required, `context_independent` true, unique normalized EN (same VI = reported in `.duplicates`, different VI = error, within and across packs), `memory.quality.check_quality` passes, no digits/number words/weekdays/months/AM/PM/noon, no bare or reply-leading yes/no/okay/ok/yeah/right/sure/so/exactly.

## Excluded categories
Bare replies (Yes, No, Okay, Right, Sure, So...); any sentence starting with them (`No problem.` removed); number, date, time, unit sentences (templates, T1); ambiguous EN (two readings); mid-sentence proper names the quality gate would need echoed; every sentence equal (case/punctuation-folded) to a string in `benchmarks/fixtures/**` (json, sentences.txt) or any string literal in other `tests/test_*.py` (`Good morning.` was dropped for this); VI that fails the gate was reworded, not weakened (e.g. `Cảm ơn sự giúp đỡ của bạn.`).

## Files
- `mac_live_translator/preloaded/{__init__,loader,schema}.py` 7/82/80 lines; `data/{daily,interview,software,workplace}.json`.
- `tests/test_phase04_preloaded_load.py` 136, `tests/test_phase04_preloaded_guard.py` 80.

## Commands
| command | result |
|---|---|
| `uv run --locked python -m pytest -q tests/test_phase04_preloaded_*.py` | exit 0, 35 passed |
| `uv run --locked python -m compileall -q <AGENTS.md path list>` | exit 0 |
| `git diff --check` | exit 0 |
Not run: full suite, benchmarks, inference (not in scope).

## Tests and what a naive version fails
- Domain on/off, unknown domain: naive "load all" fails.
- Version toggle / pack_version bump: a constant version string fails.
- Conflicting duplicate (cross-pack, in-pack after whitespace) and identical duplicate report: dict overwrite fails.
- Provenance/source/context_independent/schema errors with clear messages: a lenient loader fails.
- Unsafe entries (digits, weekday, noon, Yes, Okay-lead, quality-gate reject, `<think>`): no gate fails.
- Held-out separation (fixtures + test literals): copying benchmark sentences fails. Sanity test proves the held-out set is really found.
- Lookup exactness (case, `!`, prefix, empty): casefold/strip-punctuation matching fails.
- Rank rule via `memory.entry.RANK/replaces`: mapping curated to rank 3 fails.
- Read-only: banned write/network/sqlite tokens absent from the package source.

## Limits and blockers
- Vietnamese is authored by the model, not reviewed by a native speaker; the heuristic gate is not a proof. Native review is recommended before enabling by default.
- Held-out guard covers fixtures and test literals present now; later fixtures need the same check.
- Not wired into `memory/engine.py` or Settings (T3). No blockers.
