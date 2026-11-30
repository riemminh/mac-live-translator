# Audio fixtures

`meeting_01.wav` (16 kHz mono, ~35 s) is self-generated with macOS `say` (voice Samantha) from the self-written sentences in `sentences.txt`. No third-party rights. Regenerate with `./generate.sh`, then `uv run --locked python -m benchmarks.make_manifest`. Details and sha256: `manifest.json`.

Replay: `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav` (needs local Ollama + cached Whisper; run one benchmark at a time).
