"""diagnose_routing: pure function over fake device lists. No audio is opened."""

from mac_live_translator.audio.diagnose import diagnose_routing

BH = {"name": "BlackHole 2ch", "max_input_channels": 2, "max_output_channels": 2, "default_samplerate": 48000.0}
MO = {"name": "Multi-Output Device", "max_input_channels": 0, "max_output_channels": 2}
HP = {"name": "Headphones", "max_input_channels": 0, "max_output_channels": 2}
SEL = {"input": "BlackHole 2ch", "output": "Headphones"}


def status(report, key):
    return next(c.status for c in report.checks if c.key == key)


def test_all_ok_only_default_members_unknown():
    # proves: a good setup has no failure; Multi-Output members are always 'unknown', never claimed ok
    r = diagnose_routing([BH, MO, HP], SEL, "Multi-Output Device")
    assert r.first_failure() is None
    assert status(r, "default_output") == "ok" and status(r, "members") == "unknown"
    assert "Không kiểm tra được" in r.lines()[-1] and "Audio MIDI Setup" in r.lines()[-1]


def test_blackhole_missing_is_first_failure():
    r = diagnose_routing([MO, HP], {"input": "", "output": "Headphones"}, "Multi-Output Device")
    assert r.first_failure().key == "blackhole" and "BlackHole 2ch" in r.first_failure().text


def test_multi_output_missing_fails():
    r = diagnose_routing([BH, HP], SEL, None)
    assert r.first_failure().key == "multi_output" and "Audio MIDI Setup" in r.first_failure().text


def test_default_output_not_multi_output_warns_but_does_not_block():
    r = diagnose_routing([BH, MO, HP], SEL, "Headphones")
    assert status(r, "default_output") == "warn" and r.first_failure() is None


def test_default_output_unreadable_is_unknown():
    assert status(diagnose_routing([BH, MO, HP], SEL, None), "default_output") == "unknown"


def test_output_is_blackhole_fails():
    r = diagnose_routing([BH, MO, HP], {"input": "BlackHole 2ch", "output": "BlackHole 2ch"}, "Multi-Output Device")
    assert r.first_failure().key == "output" and "vọng" in r.first_failure().text


def test_selected_names_must_exist():
    r = diagnose_routing([BH, MO, HP], {"input": "BlackHole 2ch", "output": "USB DAC"}, "Multi-Output Device")
    assert r.first_failure().key == "output" and "USB DAC" in r.first_failure().text
    r = diagnose_routing([BH, MO, HP], {"input": "Old Mic", "output": "Headphones"}, "Multi-Output Device")
    assert r.first_failure().key == "input"


def test_mono_blackhole_warns_channels():
    mono = {**BH, "max_input_channels": 1}
    r = diagnose_routing([mono, MO, HP], {"input": "BlackHole 2ch", "output": "Headphones"}, "Multi-Output Device")
    assert status(r, "format") == "warn"
