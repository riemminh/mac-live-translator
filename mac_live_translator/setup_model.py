"""Install the pinned EnViT5 CT2 INT8 model and checksum manifest."""

from __future__ import annotations

import argparse
import inspect
import json
import shutil
import sys
import tempfile
from pathlib import Path

from mac_live_translator.config import ENGINE_ID, ENVIT5_REPO, ENVIT5_REVISION, MODEL_DIR
from mac_live_translator.translation.model_files import EXPECTED_SHA256, MANIFEST, REQUIRED, ModelNotSetUp, verify_model_dir

def write_manifest(model_dir: Path) -> None:
    data = {"engine_id": ENGINE_ID, "repo": ENVIT5_REPO, "revision": ENVIT5_REVISION, "sha256": EXPECTED_SHA256}
    (model_dir / MANIFEST).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def convert(work: Path) -> None:
    import torch
    from ctranslate2.converters import TransformersConverter
    from huggingface_hub import snapshot_download

    if "weights_only" not in inspect.signature(torch.load).parameters:
        raise RuntimeError("torch.load must support weights_only")
    print(f"Downloading {ENVIT5_REPO}@{ENVIT5_REVISION}...", flush=True)
    src = snapshot_download(ENVIT5_REPO, revision=ENVIT5_REVISION, allow_patterns=[
        "*.json", "spiece.model", "pytorch_model.bin"])
    print("Converting to CT2 INT8...", flush=True)
    load = torch.load
    try:
        torch.load = lambda *a, **k: load(*a, **{**k, "weights_only": True})
        TransformersConverter(src, load_as_float16=False, trust_remote_code=False).convert(
            str(work), quantization="int8")
    finally:
        torch.load = load
    shutil.copy2(Path(src) / "spiece.model", work / "spiece.model")


def install(target: Path, source: Path | None) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".envit5-install-", dir=target.parent) as temp:
        work = Path(temp) / "model"
        if source is None:
            convert(work)
        else:
            work.mkdir()
            for name in REQUIRED:
                shutil.copy2(source / name, work / name)
        write_manifest(work)
        verify_model_dir(work)
        backup = None
        if target.exists() or target.is_symlink():
            backup = Path(tempfile.mkdtemp(prefix=f"{target.name}.backup-", dir=target.parent)) / "model"
            target.rename(backup)
            print(f"Previous installation preserved at {backup}", flush=True)
        try:
            work.rename(target)
        except OSError:
            if backup is not None:
                backup.rename(target)
            raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-converted", type=Path, help="copy the required files from a trusted local CT2 directory")
    parser.add_argument("--model-dir", type=Path, default=MODEL_DIR)
    parser.add_argument("--with-whisper", action="store_true", help="also fetch and verify the pinned Whisper snapshot")
    args = parser.parse_args()
    target = args.model_dir.expanduser()
    try:
        verify_model_dir(target)
    except ModelNotSetUp:
        try:
            install(target, args.from_converted)
        except Exception as exc:
            parser.exit(1, f"Model setup failed: {exc}\nUse the pinned download with Internet access, "
                           "or --from-converted with a trusted Phase 06.1/07 CT2 directory.\n")
    if args.with_whisper:
        from huggingface_hub import snapshot_download
        from mac_live_translator.asr.whisper import WHISPER_SHA256, prepare_whisper
        from mac_live_translator.config import WHISPER_MODEL, WHISPER_REVISION

        try:
            snapshot_download(WHISPER_MODEL, revision=WHISPER_REVISION, allow_patterns=list(WHISPER_SHA256))
            print(f"Whisper ready: {prepare_whisper(WHISPER_MODEL)}", flush=True)
        except Exception as exc:
            parser.exit(1, f"Whisper setup failed: {exc}\n")
    print(f"Ready: {target} (all required SHA-256 checksums verified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
