"""Replay memory wiring: persistence only from the explicit --memory-db flag; env never decides (PRE-FIX FAIL: Config had no memory_persistent)."""

import argparse
import time
from types import SimpleNamespace

import pytest

from benchmarks.replay_config import add_memory_args, make_config, memory_meta
from mac_live_translator.config import Config
from mac_live_translator.memory.engine import DB_ENV, build_memory


def parse(*argv: str) -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    add_memory_args(ap)
    return ap.parse_args(list(argv))


def test_env_without_flag_means_no_persistence(monkeypatch, tmp_path):
    env_db = tmp_path / "env.db"
    monkeypatch.setenv(DB_ENV, str(env_db))
    cfg = make_config(16000, parse(), True)
    memory = build_memory(cfg, lambda *a: None)
    assert memory.persistent is None and not env_db.exists()
    assert memory_meta(cfg, memory)["memory_persistent"] is False
    memory.close()


def test_flag_opens_db_at_that_path_and_ignores_env(monkeypatch, tmp_path):
    monkeypatch.setenv(DB_ENV, str(tmp_path / "env.db"))
    flag_db = tmp_path / "flag.db"
    cfg = make_config(16000, parse("--memory-db", str(flag_db)), True)
    memory = build_memory(cfg, lambda *a: None)
    try:
        end = time.monotonic() + 3
        while not flag_db.exists() and time.monotonic() < end:
            time.sleep(0.02)  # the writer thread opens the file
        assert memory.persistent is not None and flag_db.exists() and not (tmp_path / "env.db").exists()
        assert memory_meta(cfg, memory)["memory_persistent"] is True
    finally:
        memory.close()


def test_defaults_match_production_and_knobs_are_threaded():
    f, cfg = Config.__dataclass_fields__, make_config(16000, parse(), True)
    assert (cfg.memory_domains, cfg.memory_templates, cfg.memory_preloaded) == (
        f["memory_domains"].default, f["memory_templates"].default, f["memory_preloaded"].default)
    cfg = make_config(16000, parse("--memory-domains", "daily,software", "--templates", "off", "--preloaded", "off"), True)
    assert cfg.memory_domains == ("daily", "software") and not cfg.memory_templates and not cfg.memory_preloaded
    meta = memory_meta(cfg, SimpleNamespace(persistent=None, policy="p1"))
    assert meta["memory_domains"] == ["daily", "software"] and meta["memory_policy"] == "p1"
