"""Regenerate rules/expected.json - per-chunk scores and hit ids from the Python engine.

The Rust test-suite (core/tests/parity.rs) asserts it produces the same results, so the
mobile core and the Python harness can never silently drift apart.

    python scripts/gen_expected.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dadetector.engine import CallSession  # noqa: E402
from dadetector.signals import RULES_PATH  # noqa: E402

samples = json.loads((RULES_PATH.parent / "samples.json").read_text(encoding="utf-8"))
expected: dict = {"streams": {}, "single": []}

for name in ("scam_hinglish", "scam_hindi", "scam_english"):
    s = CallSession()
    steps = []
    for line in samples[name]:
        a = s.feed(line)
        steps.append({"score": a.score, "level": a.level.value, "hit_ids": sorted(h.id for h in a.hits)})
    expected["streams"][name] = steps

for text in samples["benign"]:
    a = CallSession().feed(text)
    expected["single"].append({"text": text, "score": a.score, "level": a.level.value,
                               "hit_ids": sorted(h.id for h in a.hits)})

# Classifier probabilities on the held-out eval set (checks Rust feature hashing + maths).
from dadetector.classifier import default_classifier  # noqa: E402
from dadetector.engine import normalize  # noqa: E402

clf = default_classifier()
eval_path = RULES_PATH.parents[1] / "data" / "eval.jsonl"
expected["classifier"] = [
    {"text": r["text"], "prob": round(clf.prob(normalize(r["text"])), 6)}
    for r in (json.loads(l) for l in eval_path.read_text(encoding="utf-8").splitlines() if l.strip())
]

out = RULES_PATH.parent / "expected.json"
out.write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"wrote {out}")
