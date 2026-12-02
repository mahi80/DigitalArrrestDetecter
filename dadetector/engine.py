"""Risk engine: turns a (streaming) call transcript into a digital-arrest risk assessment."""

from __future__ import annotations

import math
import re
import time
import unicodedata
from dataclasses import dataclass, field
from enum import Enum

from .classifier import Classifier, default_classifier
from .signals import RULES, SIGNALS, STAGE_LABELS, Signal, Stage

_SC = RULES["scoring"]

# Stages that make up the scam "script". THREAT and AWARENESS are modifiers.
SCRIPT_STAGES = tuple(Stage(x) for x in _SC["script_stages"])

# Each stage can only contribute so much, so repeating one theme (e.g. a real
# police officer saying "police" ten times) cannot max out the score.
STAGE_CAP = {Stage(k): float(v) for k, v in _SC["stage_cap"].items()}

# Bonus for the *combination* of stages - this is what separates the scam script
# from an ordinary conversation that happens to mention the police.
COMBO_BONUS = {int(k): float(v) for k, v in _SC["combo_bonus"].items()}


class RiskLevel(str, Enum):
    SAFE = "safe"
    CAUTION = "caution"
    HIGH = "high"
    CRITICAL = "critical"


ADVICE: dict[RiskLevel, tuple[str, str]] = {
    RiskLevel(k): (v["en"], v["hi"]) for k, v in RULES["advice"].items()
}


def normalize(text: str) -> str:
    """NFC-normalise, lower-case Latin, collapse whitespace, strip zero-width chars."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("​", "").replace("‌", "").replace("‍", "")
    text = text.lower()
    text = re.sub(r"[\"'`’‘“”]", lambda m: "'" if m.group(0) in "'’‘`" else "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _level(score: float) -> RiskLevel:
    lv = _SC["levels"]
    if score >= lv["critical"]:
        return RiskLevel.CRITICAL
    if score >= lv["high"]:
        return RiskLevel.HIGH
    if score >= lv["caution"]:
        return RiskLevel.CAUTION
    return RiskLevel.SAFE


@dataclass
class SignalHit:
    id: str
    stage: str
    description: str
    weight: float
    hard: bool
    evidence: list[str]
    first_seen_chunk: int

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "stage": self.stage,
            "description": self.description,
            "weight": self.weight,
            "hard": self.hard,
            "evidence": self.evidence,
            "first_seen_chunk": self.first_seen_chunk,
        }


@dataclass
class Assessment:
    score: int
    level: RiskLevel
    stages: dict[str, bool]
    hits: list[SignalHit]
    new_hits: list[SignalHit]
    advice_en: str
    advice_hi: str
    should_alert: bool
    chunks_seen: int
    ml_prob: float | None = None
    llm_verdict: dict | None = None

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "level": self.level.value,
            "stages": self.stages,
            "stage_labels": {s.value: {"en": en, "hi": hi} for s, (en, hi) in STAGE_LABELS.items()},
            "hits": [h.to_dict() for h in self.hits],
            "new_hits": [h.to_dict() for h in self.new_hits],
            "advice": {"en": self.advice_en, "hi": self.advice_hi},
            "should_alert": self.should_alert,
            "chunks_seen": self.chunks_seen,
            "ml_prob": self.ml_prob,
            "llm_verdict": self.llm_verdict,
        }


def ml_aggregate(chunk_probs: list[float]) -> float | None:
    """Mean of the top-k chunk probabilities (robust to a single odd chunk)."""
    if not chunk_probs:
        return None
    k = int(_SC["ml_top_k"])
    top = sorted(chunk_probs, reverse=True)[:k]
    return sum(top) / len(top)


def score_hits(hits: dict[str, SignalHit], ml_prob: float | None = None) -> tuple[float, dict[Stage, bool]]:
    """Combine signal hits (and the classifier's view, if any) into a 0-100 risk score."""
    per_stage: dict[Stage, float] = {}
    awareness = 0.0
    hard_count = 0
    for h in hits.values():
        stage = Stage(h.stage)
        if stage is Stage.AWARENESS:
            awareness += h.weight  # negative
            continue
        per_stage[stage] = per_stage.get(stage, 0.0) + h.weight
        hard_count += h.hard

    raw = sum(min(v, STAGE_CAP[s]) for s, v in per_stage.items())
    stages_present = {s: per_stage.get(s, 0) > 0 for s in SCRIPT_STAGES}
    n_stages = sum(stages_present.values())
    raw += COMBO_BONUS.get(n_stages, 0.0)

    # Isolation + extraction together is the signature of the scam even
    # without the impersonation opener (which may have happened before the
    # user started the detector).
    if stages_present[Stage.ISOLATION] and stages_present[Stage.EXTRACTION]:
        raw += _SC["isolation_extraction_bonus"]
    if hard_count >= _SC["multi_hard_min"]:
        raw += _SC["multi_hard_bonus"]

    # Awareness talk dampens, but can never fully cancel hard evidence.
    if awareness:
        floor = _SC["awareness_floor_per_hard"] * hard_count
        raw = max(raw + awareness, min(raw, floor))

    # Classifier: adds up to ml_weight when it is confident the talk is a scam. Applied after
    # the awareness dampener - the classifier was trained on "discussing scams" negatives.
    if ml_prob is not None and ml_prob > _SC["ml_threshold"]:
        thr = _SC["ml_threshold"]
        raw += _SC["ml_weight"] * (ml_prob - thr) / (1.0 - thr)

    raw = max(raw, 0.0)
    # Saturating curve: raw 4 ≈ 37, raw 8 ≈ 60, raw 12 ≈ 75, raw 16 ≈ 84
    score = 100.0 * (1.0 - math.exp(-raw / _SC["curve_k"]))
    return score, stages_present


class CallSession:
    """Stateful analyser for one call. Feed it transcript chunks as they arrive."""

    def __init__(
        self,
        session_id: str | None = None,
        alert_threshold: RiskLevel = RiskLevel.HIGH,
        classifier: Classifier | None | bool = True,
    ):
        self.session_id = session_id
        self.created_at = time.time()
        self.updated_at = self.created_at
        self.alert_threshold = alert_threshold
        self._chunks: list[str] = []
        self._text = ""
        self._hits: dict[str, SignalHit] = {}
        self._alerted_level: RiskLevel | None = None
        self._ml_probs: list[float] = []
        self._clf = default_classifier() if classifier is True else (classifier or None)
        self.last: Assessment | None = None

    @property
    def transcript(self) -> str:
        return " ".join(self._chunks)

    def feed(self, chunk: str) -> Assessment:
        chunk = chunk.strip()
        if chunk:
            self._chunks.append(chunk)
            if self._clf is not None:
                self._ml_probs.append(self._clf.prob(normalize(chunk)))
        self.updated_at = time.time()
        chunk_idx = len(self._chunks)
        # Re-scan the normalised full transcript so phrases split across
        # speech-recognition chunks are still caught. Calls are short; this is cheap.
        self._text = normalize(self.transcript)

        new_hits: list[SignalHit] = []
        for sig in SIGNALS:
            evidence = sig.find(self._text)
            if not evidence:
                continue
            if sig.id in self._hits:
                existing = self._hits[sig.id]
                for e in evidence:
                    if e not in existing.evidence:
                        existing.evidence.append(e)
                continue
            hit = _make_hit(sig, evidence, chunk_idx)
            self._hits[sig.id] = hit
            new_hits.append(hit)

        ml_prob = ml_aggregate(self._ml_probs)
        score, stages = score_hits(self._hits, ml_prob)
        level = _level(score)
        order = list(RiskLevel)
        should_alert = order.index(level) >= order.index(self.alert_threshold) and (
            self._alerted_level is None or order.index(level) > order.index(self._alerted_level)
        )
        if should_alert:
            self._alerted_level = level

        en, hi = ADVICE[level]
        self.last = Assessment(
            score=round(score),
            level=level,
            stages={s.value: v for s, v in stages.items()},
            hits=sorted(self._hits.values(), key=lambda h: h.first_seen_chunk),
            new_hits=new_hits,
            advice_en=en,
            advice_hi=hi,
            should_alert=should_alert,
            chunks_seen=chunk_idx,
            ml_prob=None if ml_prob is None else round(ml_prob, 4),
        )
        return self.last


def _make_hit(sig: Signal, evidence: list[str], chunk_idx: int) -> SignalHit:
    return SignalHit(
        id=sig.id,
        stage=sig.stage.value,
        description=sig.description,
        weight=sig.weight,
        hard=sig.hard,
        evidence=list(dict.fromkeys(evidence)),
        first_seen_chunk=chunk_idx,
    )


def analyze(text: str, use_ml: bool = True) -> Assessment:
    """One-shot analysis of a complete transcript."""
    return CallSession(classifier=use_ml).feed(text)
