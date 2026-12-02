import json
from pathlib import Path

from dadetector import CallSession
from dadetector.classifier import default_classifier, feature_indices, tokenize
from dadetector.engine import normalize
from dadetector.samples import BENIGN

EVAL = [json.loads(l) for l in (Path(__file__).parents[1] / "data" / "eval.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def test_tokenizer_keeps_devanagari_words_whole():
    assert tokenize(normalize("आपके खिलाफ वारंट, sir!")) == ["आपके", "खिलाफ", "वारंट", "sir"]


def test_features_are_deterministic():
    assert feature_indices("digital arrest") == feature_indices("digital arrest")


def test_classifier_quality_on_held_out_set():
    """Guard against regressions when retraining: F1 on the hand-written eval set."""
    clf = default_classifier()
    pred = [clf.prob(normalize(r["text"])) >= 0.5 for r in EVAL]
    gold = [bool(r["label"]) for r in EVAL]
    tp = sum(p and g for p, g in zip(pred, gold))
    prec = tp / max(1, sum(pred))
    rec = tp / max(1, sum(gold))
    assert rec >= 0.85 and prec >= 0.75, (rec, prec)


def test_classifier_alone_keeps_normal_calls_safe():
    for text in BENIGN:
        assert CallSession().feed(text).level.value == "safe", text
