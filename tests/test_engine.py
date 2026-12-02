import json

import pytest

from dadetector import CallSession, RiskLevel, analyze
from dadetector.samples import BENIGN, SCAM_DEVANAGARI, SCAM_ENGLISH, SCAM_HINGLISH
from dadetector.signals import RULES_PATH, SIGNALS


@pytest.mark.parametrize("script", [SCAM_HINGLISH, SCAM_DEVANAGARI, SCAM_ENGLISH], ids=["hinglish", "hindi", "english"])
def test_scam_scripts_reach_critical_with_all_stages(script):
    s = CallSession()
    for line in script:
        a = s.feed(line)
    assert a.level is RiskLevel.CRITICAL
    assert all(a.stages.values()), a.stages


@pytest.mark.parametrize("text", BENIGN)
def test_benign_calls_stay_safe(text):
    assert analyze(text).level is RiskLevel.SAFE


def test_alert_fires_once_per_level():
    s = CallSession()
    levels = [a.level for a in (s.feed(l) for l in SCAM_HINGLISH) if a.should_alert]
    assert levels == [RiskLevel.HIGH, RiskLevel.CRITICAL]


def test_phrase_split_across_chunks_is_caught():
    s = CallSession()
    s.feed("aap abhi se digital")
    assert "digital_arrest_phrase" in {h.id for h in s.feed("arrest mein hain").hits}


def test_awareness_talk_cannot_cancel_a_real_scam():
    s = CallSession()
    for line in SCAM_ENGLISH:
        s.feed(line)
    assert s.feed("is this a scam?").level is RiskLevel.CRITICAL


def test_expected_fixture_is_up_to_date():
    """rules/expected.json drives the Rust parity test - regenerate with scripts/gen_expected.py."""
    expected = json.loads((RULES_PATH.parent / "expected.json").read_text(encoding="utf-8"))
    s = CallSession()
    got = [s.feed(l).score for l in SCAM_HINGLISH]
    assert got == [step["score"] for step in expected["streams"]["scam_hinglish"]]


def test_patterns_avoid_python_only_regex_syntax():
    """Rules are shared with the Rust `regex` crate: no look-around or back-references."""
    for sig in SIGNALS:
        for p in sig.latin:
            for bad in ("(?=", "(?!", "(?<=", "(?<!", "\\1"):
                assert bad not in p, f"{sig.id}: {p}"
