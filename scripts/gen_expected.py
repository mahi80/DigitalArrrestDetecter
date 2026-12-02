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

out = RULES_PATH.parent / "expected.json"
out.write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"wrote {out}")
