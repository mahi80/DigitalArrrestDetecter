"""Sample transcripts (rules/samples.json) used by the demo and both test-suites.

Scam scripts are composites of publicly reported digital-arrest calls; names are fictional.
"""

import json

from .signals import RULES_PATH

_S = json.loads((RULES_PATH.parent / "samples.json").read_text(encoding="utf-8"))

SCAM_HINGLISH: list[str] = _S["scam_hinglish"]
SCAM_DEVANAGARI: list[str] = _S["scam_hindi"]
SCAM_ENGLISH: list[str] = _S["scam_english"]
BENIGN: list[str] = _S["benign"]
