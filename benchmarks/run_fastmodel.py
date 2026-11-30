"""Retired Phase 05 comparison. Historical JSONL and report readers are preserved."""

import argparse


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("gemma", "ct2", "whisper"))
    parser.parse_known_args()
    parser.error("Legacy Gemma and candidate benchmarks retired. Use benchmarks.run_replay for EnViT5.")


if __name__ == "__main__":
    raise SystemExit(main())
