"""Data types of the template engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class TemplateDataError(ValueError):
    """The template data file is malformed. Raised at load time, never during matching."""


@dataclass(frozen=True)
class Slot:
    """One parsed slot: exact source span text, canonical typed value, and its Vietnamese rendering."""

    kind: str
    text: str
    value: Any
    vi: str
    start: int = 0
    end: int = 0


@dataclass(frozen=True)
class TemplateMatch:
    vi: str
    template_id: str
    template_set_version: str
    slots: dict[str, Slot] = field(default_factory=dict)
    domain: str = ""
    polarity: str = ""
