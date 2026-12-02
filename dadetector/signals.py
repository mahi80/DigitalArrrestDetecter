"""Signal catalogue for the "digital arrest" scam script, loaded from the shared rules file.

`rules/rules.json` is the single source of truth, used by both this Python harness and the
Rust core (`core/`) that ships inside the Android / iOS apps. Edit rules there, then run
`pytest` and `cargo test` - both suites check the same sample transcripts.

A digital-arrest call walks through the same stages:
    1. IMPERSONATION  - caller claims to be CBI / police / ED / customs / courier / TRAI
    2. ACCUSATION     - "a parcel in your name has drugs", "your Aadhaar is used in money laundering"
    3. ISOLATION      - "don't tell anyone", "stay on video call", "you are under digital arrest"
    4. EXTRACTION     - "transfer money to an RBI safe account for verification, it is refundable"
plus THREAT/URGENCY pressure, and AWARENESS (negative evidence: someone *discussing* scams).

Latin patterns (English + Hinglish) are case-insensitive regexes over normalised text.
Devanagari patterns are plain substrings, because regex word boundaries break on vowel signs.
Patterns must stay within the syntax shared by Python `re` and Rust `regex` (no look-around,
no back-references).
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

RULES_PATH = Path(os.getenv("DAD_RULES_PATH", Path(__file__).resolve().parents[1] / "rules" / "rules.json"))
RULES: dict = json.loads(RULES_PATH.read_text(encoding="utf-8"))


class Stage(str, Enum):
    IMPERSONATION = "impersonation"
    ACCUSATION = "accusation"
    ISOLATION = "isolation"
    EXTRACTION = "extraction"
    THREAT = "threat"
    AWARENESS = "awareness"


STAGE_LABELS: dict[Stage, tuple[str, str]] = {
    Stage(k): (v["en"], v["hi"]) for k, v in RULES["stages"].items()
}


@dataclass(frozen=True)
class Signal:
    id: str
    stage: Stage
    weight: float
    description: str
    latin: tuple[str, ...] = ()
    devanagari: tuple[str, ...] = ()
    hard: bool = False  # something no genuine agency ever says on a call
    _compiled: tuple[re.Pattern[str], ...] = field(default=(), init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_compiled", tuple(re.compile(p, re.IGNORECASE) for p in self.latin))

    def find(self, text: str) -> list[str]:
        """Return the matched snippets (empty list if no match)."""
        hits = [m.group(0) for rx in self._compiled if (m := rx.search(text))]
        hits += [n for n in self.devanagari if n in text]
        return hits


SIGNALS: tuple[Signal, ...] = tuple(
    Signal(
        id=s["id"],
        stage=Stage(s["stage"]),
        weight=float(s["weight"]),
        description=s["description"],
        latin=tuple(s["latin"]),
        devanagari=tuple(s["devanagari"]),
        hard=bool(s["hard"]),
    )
    for s in RULES["signals"]
)
SIGNALS_BY_ID: dict[str, Signal] = {s.id: s for s in SIGNALS}
