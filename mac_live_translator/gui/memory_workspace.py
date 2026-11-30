"""Own the same translation memory for the live session and the manager."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import fields
from typing import Callable

from mac_live_translator.config import Config
from mac_live_translator.memory.engine import TranslationMemory, build_memory


class MemoryWorkspace:
    def __init__(self) -> None:
        self.tasks = ThreadPoolExecutor(max_workers=1, thread_name_prefix="memory-manager")
        self.memory: TranslationMemory | None = None
        self._signature: tuple | None = None
        self._started = False
        self.error = ""

    def for_config(self, cfg: Config, starting: bool = False) -> TranslationMemory | None:
        signature = (cfg.translation_model, *(getattr(cfg, f.name) for f in fields(Config)
                                             if f.name.startswith("memory_")))
        if signature != self._signature:
            old, started = self.memory, self._started
            self.release()
            self.error = ""
            self.memory = build_memory(cfg, self._notify)
            self._signature = signature
            if old and self.memory and (old.model, old.policy) == (self.memory.model, self.memory.policy):
                for entry in old.session.entries():
                    self.memory.session.put(entry)
                self._started = started
        if starting and self.memory is not None:
            if self._started:
                self.memory.reset_session()
            self._started = True
        return self.memory

    def _notify(self, kind: str, data: dict) -> None:
        if kind == "error":
            self.error = str(data["text"])
            if self.memory is not None and self.memory.emit != self._notify:
                self.memory.emit(kind, data)

    def release(self) -> None:
        if self.memory is not None:
            self.memory.close(timeout=None)
        self.memory, self._signature, self._started = None, None, False

    def opt_out(self) -> None:
        if self.memory is not None and self.memory.persistent is not None:
            self.memory.disable_persistent()
            self._signature = None

    def close_saved_store(self) -> None:
        """Drain the disabled writer before physical deletion, preserving Session RAM."""
        self.opt_out()
        if self.memory is not None and self.memory.persistent is not None:
            self.memory.persistent.stop(timeout=None)

    def session_memory(self, cfg: Config, emit: Callable[[str, dict], None]) -> TranslationMemory | None:
        memory = self.tasks.submit(self.for_config, cfg, True).result()
        if self.error:
            emit("error", {"text": self.error, "fatal": False})
        return memory
