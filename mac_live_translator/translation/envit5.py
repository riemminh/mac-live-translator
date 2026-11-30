"""EnViT5 (CTranslate2 INT8) EN->VI engine: one warm, offline, thread-safe instance per app."""

from __future__ import annotations

import re
import threading
import time
from contextvars import ContextVar
from pathlib import Path
from typing import Callable, Protocol

from mac_live_translator.config import ENGINE_ID, MODEL_DIR
from mac_live_translator.translation.model_files import verify_model_dir as check_model_dir

MAX_DECODING_LENGTH = 256  # a hypothesis this long never reached EOS
BEAM_SIZE = 1  # greedy: P50 125 ms vs 176 ms at beam 4 (F_benchmark.md)
SPECIAL = {"</s>", "<pad>", "<unk>"}
inference_observer: ContextVar[Callable[[str, dict], None] | None] = ContextVar("inference_observer", default=None)


def _observe(event: str, data: dict) -> None:
    observer = inference_observer.get()
    if observer is not None:
        observer(event, data)


class CancelToken(Protocol):
    """Anything with is_set(): a threading.Event or a CancelAny."""

    def is_set(self) -> bool: ...


class TranslationCancelled(Exception):
    """Raised when a translation was cancelled before it started."""


class StaleResult(TranslationCancelled):
    """The translation finished but was cancelled meanwhile: the result is discarded."""


class IncompleteTranslation(RuntimeError):
    """Empty, truncated or absurd output: never a successful final, never cached."""


def clean(raw: str) -> str:
    """Strip the echoed 'vi:' tag and collapse whitespace."""
    vi = re.sub(r"\s+", " ", raw).strip()
    return vi[3:].lstrip() if vi.lower().startswith("vi:") else vi


def validate(en: str, vi: str, out_tokens: int, in_tokens: int) -> str:
    """Return vi when it is a complete translation of en, else raise IncompleteTranslation."""
    if not vi:
        raise IncompleteTranslation("Translation is empty.")
    if out_tokens >= MAX_DECODING_LENGTH:
        raise IncompleteTranslation("Translation hit the decoding limit without finishing; rejected.")
    if out_tokens > 4 * in_tokens + 16 or len(vi) > 1000:
        raise IncompleteTranslation("Translation length is absurd for the input; rejected.")
    return vi


class Envit5Engine:
    """Loads the CT2 model once; translate() is serialized by a lock (CT2 batch is not interruptible)."""

    def __init__(self, model_dir: Path = MODEL_DIR) -> None:
        self.model_dir = model_dir
        self.loads = 0
        self._load_lock = threading.Lock()
        self._run_lock = threading.Lock()
        self._translator: object = None
        self._sp: object = None

    def load(self) -> None:
        """Load model and tokenizer (idempotent), then warm up. Raises ModelNotSetUp if absent."""
        with self._load_lock:
            if self._translator is not None:
                return
            path = check_model_dir(self.model_dir)
            import ctranslate2  # local imports: nothing heavy or network-capable at import time
            import sentencepiece

            sp = sentencepiece.SentencePieceProcessor(model_file=str(path / "spiece.model"))
            translator = ctranslate2.Translator(
                str(path), device="cpu", compute_type="int8", intra_threads=2, inter_threads=1
            )
            self._decode("Hello, thank you.", sp, translator, warmup=True)
            self._sp, self._translator = sp, translator
            self.loads += 1

    def translate(self, text: str) -> tuple[str, int, int]:
        """Return (vietnamese, output_tokens, input_tokens). Validation is the caller's job."""
        self.load()
        return self._decode(text, self._sp, self._translator)

    def _decode(self, text: str, sp: object, tr: object, warmup: bool = False) -> tuple[str, int, int]:
        pieces = sp.encode("en: " + text.strip(), out_type=str) + ["</s>"]  # type: ignore[attr-defined]
        with self._run_lock:
            started = time.monotonic()
            try:
                hyp = tr.translate_batch(  # type: ignore[attr-defined]
                    [pieces], beam_size=BEAM_SIZE, max_decoding_length=MAX_DECODING_LENGTH
                )[0].hypotheses[0]
            finally:
                if not warmup:
                    _observe("engine_inference", {"seconds": time.monotonic() - started})
        out = [p for p in hyp if p not in SPECIAL]
        return clean(sp.decode(out)), len(hyp), len(pieces)  # type: ignore[attr-defined]


_engine = Envit5Engine()


def get_engine() -> Envit5Engine:
    """The single app-wide instance, reused across Start/Stop."""
    return _engine


def check_ready(model: str = ENGINE_ID) -> None:
    """Load and warm the engine now; raises a clear error when the model is not set up."""
    get_engine().load()


def translate(text: str, model: str = ENGINE_ID) -> str:
    """Synchronous translation for warm-up and tests."""
    en = text.strip()
    if not en:
        raise IncompleteTranslation("Input is empty.")
    vi, out, inp = get_engine().translate(en)
    return validate(en, vi, out, inp)


def translate_stream(
    text: str,
    model: str,
    on_token: Callable[[str], None],
    stop: CancelToken,
    on_request_start: Callable[[], None] | None = None,
    on_stats: Callable[[dict], None] | None = None,
    context: str = "",
) -> str:
    """Translate text; on_token gets the whole validated result once (no partial tokens).

    `model` and `context` are accepted for call compatibility and ignored (one engine, no context).
    Cancellation is checked before the call and after it returns; a stale result is discarded.
    """
    if stop.is_set():
        _observe("engine_request_outcome", {"outcome": "cancelled"})
        raise TranslationCancelled("Request cancelled before start")
    en = text.strip()
    if not en:
        raise IncompleteTranslation("Input is empty.")
    if on_request_start:
        on_request_start()
    t0 = time.monotonic()
    vi, out, inp = get_engine().translate(en)
    if stop.is_set():
        _observe("engine_request_outcome", {"outcome": "stale"})
        raise StaleResult("Request cancelled while translating; result discarded")
    vi = validate(en, vi, out, inp)
    if on_stats:
        on_stats({"eval_duration": int((time.monotonic() - t0) * 1e9), "eval_count": out, "prompt_eval_count": inp})
    on_token(vi)
    return vi
