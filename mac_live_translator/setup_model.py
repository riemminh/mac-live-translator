"""One-time setup: download the pinned EnViT5 revision, convert to CT2 INT8, write the manifest.

  uv run --locked --group setup python -m mac_live_translator.setup_model [--from-converted DIR]

Only this command touches the network; the app never does. It uses the pinned revision only,
never trust_remote_code, never repo scripts. The checkpoint is a pickle (pytorch_model.bin), so
it is loaded only through torch with weights_only=True; if that protection is missing, it stops.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

from mac_live_translator.config import ENGINE_ID, ENVIT5_REPO, ENVIT5_REVISION, MODEL_DIR
from mac_live_translator.translation.model_files import MANIFEST, ModelNotSetUp, check_model_dir

# sha256 of the model.bin measured in Phase 05 (F_benchmark.md); a pre-converted dir must match it.
KNOWN_MODEL_SHA256 = "aa117dc06b26f018f1ae8a89f99af4f369c0a26a6bac543f575bce0c62bd2f08"
TOKENIZER_FILES = ("spiece.model", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json")


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_manifest(model_dir: Path) -> str:
    sha = sha256_of(model_dir / "model.bin")
    data = {"engine_id": ENGINE_ID, "repo": ENVIT5_REPO, "revision": ENVIT5_REVISION, "model_bin_sha256": sha}
    (model_dir / MANIFEST).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return sha


def convert(target: Path) -> None:
    """Download the pinned revision into a temp dir next to target and convert it there."""
    import torch

    if "weights_only" not in torch.load.__code__.co_varnames:
        sys.exit("torch.load has no weights_only protection; refusing to load the pickle checkpoint.")
    from huggingface_hub import snapshot_download

    work = target.with_name(target.name + ".tmp")
    shutil.rmtree(work, ignore_errors=True)
    print(f"[1/3] downloading {ENVIT5_REPO}@{ENVIT5_REVISION[:7]} (pinned) ...", flush=True)
    src = snapshot_download(ENVIT5_REPO, revision=ENVIT5_REVISION, allow_patterns=[
        "*.json", "spiece.model", "pytorch_model.bin"])  # no tf/flax weights, no *.py scripts
    print("[2/3] converting to CT2 int8 (weights_only load, no remote code) ...", flush=True)
    real_load = torch.load
    torch.load = lambda *a, **k: real_load(*a, **{**k, "weights_only": True})  # type: ignore[assignment]
    from ctranslate2.converters import TransformersConverter

    TransformersConverter(src, load_as_float16=False, trust_remote_code=False, revision=None).convert(
        str(work), quantization="int8", force=True)
    for name in TOKENIZER_FILES:
        shutil.copy2(Path(src) / name, work / name)
    shutil.rmtree(target, ignore_errors=True)
    work.rename(target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from-converted", type=Path, help="reuse a CT2 dir whose model.bin sha256 is the known one")
    parser.add_argument("--model-dir", type=Path, default=MODEL_DIR)
    args = parser.parse_args()
    target: Path = args.model_dir
    try:
        check_model_dir(target)
        print(f"Already set up: {target} (sha256 {sha256_of(target / 'model.bin')})")
        return 0
    except ModelNotSetUp:
        pass
    target.parent.mkdir(parents=True, exist_ok=True)
    if args.from_converted:
        sha = sha256_of(args.from_converted / "model.bin")
        if sha != KNOWN_MODEL_SHA256:
            sys.exit(f"sha256 {sha} does not match the known {KNOWN_MODEL_SHA256}; refusing.")
        print("[1/1] sha256 verified, copying ...", flush=True)
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(args.from_converted, target)
    else:
        convert(target)
    print(f"[3/3] manifest written. model.bin sha256 {write_manifest(target)}")
    check_model_dir(target)
    print(f"Ready: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
