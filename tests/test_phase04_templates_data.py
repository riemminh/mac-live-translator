"""Template data: load-time validation, per-template self-test against examples_v1.json, timing."""

import json
import time
from pathlib import Path

import pytest

from mac_live_translator.templates import TemplateDataError, load_templates, match_template
from mac_live_translator.templates.loader import DATA_DIR, DEFAULT_FILE

EXAMPLES = json.loads((DATA_DIR / "examples_v1.json").read_text(encoding="utf-8"))["templates"]
VERSION, BUCKETS = load_templates()
ALL = {t.id: t for ts in BUCKETS.values() for t in ts}


def test_every_template_has_examples_and_vice_versa():
    assert set(ALL) == set(EXAMPLES) and len(ALL) >= 15


@pytest.mark.parametrize("tid", sorted(ALL))
def test_template_selftest(tid):
    ex = EXAMPLES[tid]
    assert len(ex["examples"]) >= 2 and len(ex["counter_examples"]) >= 3
    for pair in ex["examples"]:
        m = match_template(pair["en"])
        assert m is not None and m.template_id == tid and m.vi == pair["vi"], pair
    for bad in ex["counter_examples"]:
        m = match_template(bad)
        assert m is None or m.template_id != tid, bad


def test_version_in_result():
    assert match_template("It is 3 PM.").template_set_version == VERSION


def _data(tmp_path: Path, **patch) -> Path:
    t = {"id": "x", "domain": "daily", "polarity": "affirmative", "en": "It is {time}.", "vi": "Bây giờ là {time}."}
    t.update(patch.pop("t", {}))
    doc = {"schema_version": 1, "template_set_version": "9", "templates": [t]}
    doc.update(patch)
    p = tmp_path / "t.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def test_valid_custom_file_loads(tmp_path):
    assert load_templates(_data(tmp_path))[0] == "9"


@pytest.mark.parametrize("patch,msg", [
    ({"schema_version": 2}, "schema_version"),
    ({"template_set_version": ""}, "template_set_version"),
    ({"templates": []}, "non-empty"),
    ({"t": {"polarity": None}}, "polarity"),
    ({"t": {"polarity": "maybe"}}, "polarity"),
    ({"t": {"domain": "sports"}}, "domain"),
    ({"t": {"vi": "Bây giờ là {date}."}}, "slot sets differ"),
    ({"t": {"vi": "Bây giờ là."}}, "slot sets differ"),
    ({"t": {"en": "It is {clock}.", "vi": "Bây giờ là {clock}."}}, "known types"),
    ({"t": {"en": "It is {time} {time}.", "vi": "{time} {time}"}}, "distinct"),
    ({"t": {"en": "It is 3 PM.", "vi": "Bây giờ là 3 PM."}}, "slots"),
    ({"t": {"en": "{time} is now."}}, "start with a word"),
    ({"t": {"en": "It is {time}"}}, "end with"),
    ({"t": {"en": "It is {time}?"}}, "end with"),
    ({"t": {"polarity": "negative"}}, "negation"),
    ({"t": {"en": "It is not {time}."}}, "negation"),
    ({"t": {"ranges": {"number": [0, 5]}}}, "range"),
    ({"t": {"id": ""}}, "id"),
    ({"t": {"vi": ""}}, "non-empty"),
])
def test_malformed_data_raises_clear_error(tmp_path, patch, msg):
    with pytest.raises(TemplateDataError, match=msg):
        load_templates(_data(tmp_path, **patch))


def test_duplicate_ids_and_unreadable_file(tmp_path):
    p = _data(tmp_path)
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["templates"].append(dict(doc["templates"][0]))
    p.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(TemplateDataError, match="duplicate"):
        load_templates(p)
    with pytest.raises(TemplateDataError, match="cannot read"):
        load_templates(tmp_path / "missing.json")
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(TemplateDataError, match="cannot read"):
        load_templates(p)


def test_default_file_is_the_versioned_data():
    assert DEFAULT_FILE.name == "templates_v1.json"


def test_matching_is_fast():
    texts = ["The meeting starts at 3 PM.", "We need 15 days.", "Something unrelated entirely.", "It is 3 PM."]
    match_template(texts[0])  # warm: load + compile once
    t0 = time.perf_counter()
    for _ in range(200):
        for s in texts:
            match_template(s)
    per_call_ms = (time.perf_counter() - t0) * 1000 / 800
    assert per_call_ms < 5  # generous sanity bound, not a benchmark claim
