# Target architecture

```mermaid
flowchart TD
 A[BlackHole capture 20ms] --> B[Existing Whisper MLX ASR]
 B --> C[Existing scheduler + revision ownership]
 C --> D[Normalize + dedup]
 D --> E{Exact lookup safe?}
 E -->|hit| V[Validate + publish]
 E -->|miss| T{Curated template safe?}
 T -->|hit| V
 T -->|miss| F[Optional candidate retrieval]
 F --> G{Rule-proven equivalence?}
 G -->|yes| V
 G -->|no| M[Qualified fast model]
 M --> Q{Runtime quality gate}
 Q -->|pass| V
 Q -->|fail or disabled| L[Local LLM fallback]
 L --> V
 V --> U[Qt caption / history]
 V -->|Valid final commit only| S[Session memory]
 S -->|Explicit opt-in + async| P[SQLite persistent memory]
```

Default before fast model qualification: exact → template → local LLM. Fuzzy/semantic optional and bounded. On rejected cache hit proceed to next tier, on invalid LLM output emit failure (no endless retry or made-up translation). Never run fast model and LLM in parallel on every request.

## Request/result contract
Prefer small dataclasses in existing `translation/models.py` or split only when near 200 lines.
- `TranslationRequest`: session_id/generation, segment_id, revision, fragment_id (optional), source_text, context, stage (draft/stable/final), kind (fragment/full), deadline/created_at; cancel token separate if needed.
- `TranslationResult`: request identity, source text, Vietnamese, source tier (`session_exact`, `persistent_exact`, `preloaded_exact`, `template`, `fuzzy_verified`, `semantic_verified`, `fast_model`, `llm`), model/version, status, validation/rejection reason, timestamps. Composite final with mixed sources must identify per-fragment sources or label mixed, not invent a single tier.
- Existing `emit(kind, data)` can be extended; every UI event carries generation, segment ID, revision, stage; old generation discarded after Stop/Start. Use monotonic timestamps for duration, wall clock only for display.
- Cache hit emits normal partial/final event contract; do not bypass scheduler or UI stale checks. Engine only resolves translation; worker owns scheduling/commit. No separate second scheduler.
- Dedup identity includes effective text/context/model/policy and segment/revision ownership; single-flight across equivalent in-flight requests only if cancellation subscribers handled correctly, otherwise per-session per-revision dedup first.

## Normalization / Exact
Unicode NFC, trim, collapse safe whitespace. Preserve case, punctuation, apostrophes, hyphens, decimal, units, question marks and contractions. Do not strip negations or stem. Key = tuple of source/target language, canonical text, kind, context scope, context fingerprint if used, glossary/policy version, applicable model namespace. Python dict sufficient; no cryptographic hash needed in RAM. If using digest, verify original key and schema. Default exact reuse only within matching context or explicitly context-independent curated entries. Short ambiguous replies need context. Use bounded LRU; starting cap e.g. 2,000 session and 10,000 persistent RAM entries, configurable and measure actual RAM. Do not load unlimited DB.

## Translation Memory
Three stores, one interface (lookup/commit/reset). Session in RAM per session. Preloaded read-only versioned JSON curated domain sentences; no hidden test answers. Persistent SQLite opt-in disabled default, app-private directory, parameterized SQL, schema migrations, one writer/background queue, bounded batches, lifecycle flush on Stop/Exit or explicit failure status. RAM index loaded/updated off UI, no DB I/O in audio callback. Suggested precedence user-verified context-safe > curated context-safe > model-generated compatible entries, deterministic conflicts. Metadata: EN, VI, normalized key, scope, kind, provenance, model/version, policy version, verification (curated/user_verified/model_generated), timestamps, hit count. No automatic upgrade to verified. Only persist full validated final pairs (not drafts, fragments, cancelled, context-ambiguous unless scoped); session fragment cache if safe separate. Import JSON schema/version/lang validation, size/count limits, duplicate handling, preview before import; imports unverified unless user explicitly confirms trust. Export/clear/delete UI; disabling persistent must stop reads/writes, purge RAM persistent index; clarify existing disk data remains until clear. SQLite deletion is logical, not guaranteed secure erasure. No plaintext exports without user action. Ignore DB/sidecars in git. Do not persist full raw audio or meeting history by default.

## Templates & guards
Curated anchored patterns with strict typed slot parser, stable text and order. Example `The meeting starts at {time}.` → `Cuộc họp bắt đầu lúc {time}.` Preserve timezone, date locale, units; ambiguous dates reject. Reject extra unmatched words, new negation/modal/subject/object. Template-generated output validates all slots; no arbitrary string substitution. Template version in cache key. Fuzzy RapidFuzz candidate retrieval only, length/keyword/domain buckets and top-K (start 5), budget e.g. 10ms; guard must prove equivalence, not just fail to detect differences. Examples of safe reuse may be pre-curated aliases with known equivalence; if only near similarity then miss. Optional embedding candidate retrieval off hot path until measured; no automatic reuse from cosine similarity. Check negation, modality, tense/aspect, named entities, quantity/units, direction, question intent, subject/object and context. Heuristics are not proof of translation correctness; use conservative fallback and held-out evaluation.

## Fast adapter and fallback
Keep existing Ollama client; add fast adapter only after benchmark. Load once, warm before capture; offline after install. Limit CT2 threads (start 2 and compare 1/2/4); do not assume Metal support. Fast adapter may be non-streaming. Runtime reject empty/truncated/obvious untranslated text, corrupt output, number/entity mismatch when detectable, high-risk categories determined by evaluation. Model score is not calibrated accuracy. If a backend cannot cancel mid-inference, discard stale output; measure wasted compute and cap queued work. Optional fast-only is diagnostic, explicit failure not fallback; LLM-only preserved for baseline. Avoid silent engine switch.

## Scheduler and commit
Audio callback enqueue only; ASR thread and UI never wait for DB or inference. One inference consumer baseline; low priority reconciliation must not starve final or spin. New revisions invalidate only invalid prefix/fragments; do not infer identical effective requests. No new draft when final waiting/backlog. Preserve stable prefix only if source alignment and revision remain valid; no blind Vietnamese concatenation across risky boundaries. Coalesce partial updates (e.g. 50–100ms), final/status/error reliable; handle overload visibly, measure drops. Cancel all active work on Stop; generation fence at worker, UI and persistence. Do not claim Stop completed until capture stopped; prevent old worker emitting into new generation. Single final commit exactly once per valid segment after validation. Store current final EN/VI separately from draft. No stale DB commit after reset/clear; use generation fence + writer ordering.

## Suggested target files (not mandatory)
Keep `asr/`, `audio/`, `pipeline/live.py`, `translation/{scheduler,worker,worker_jobs,ollama,policy,reconcile,speculative,speculative_worker,models,cues}.py` where useful. Add `translation/engine.py`, `normalization.py`, `memory.py`, `memory_store.py`, `templates.py`, `guard.py`, optional `matching.py`, `fast_model.py`. UI split by actual responsibilities, see UI spec. No duplicate state stores or abstraction for future backends. All handwritten .py ≤200 lines. Update `events.py`, `config.py`, package exports and `uv.lock` as necessary.
