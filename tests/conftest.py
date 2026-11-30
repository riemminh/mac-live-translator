"""Unit tests never depend on the local translation model being installed."""

import pytest


@pytest.fixture(autouse=True)
def _model_is_set_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("mac_live_translator.gui.engine_status.model_problem", lambda: "")
