"""Curated strict typed templates (Phase 04). Public API: match_template."""

from mac_live_translator.templates.loader import TemplateDataError, load_templates
from mac_live_translator.templates.matcher import match_template
from mac_live_translator.templates.model import Slot, TemplateMatch

__all__ = ["Slot", "TemplateDataError", "TemplateMatch", "load_templates", "match_template"]
