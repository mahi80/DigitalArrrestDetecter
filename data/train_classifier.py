"""Train the on-device classifier and write rules/classifier.bin.

    python data/gen_dataset.py && python data/make_eval.py
    python data/train_classifier.py

Reports per-utterance precision/recall on the hand-written held-out set for:
rules only, classifier only, and the combined engine.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dadetector.classifier import N_BUCKETS, Classifier, feature_indices  # noqa: E402
from dadetector.engine import normalize  # noqa: E402


def load(name: str) -> list[dict]:
    return [json.loads(l) for l in (ROOT / "data" / name).read_text(encoding="utf-8").splitlines() if l.strip()]


def featurize(texts: list[str]) -> csr_matrix:
    rows, cols, vals = [], [], []
    for r, t in enumerate(texts):
        idx = feature_indices(normalize(t))
        v = 1.0 / np.sqrt(len(idx)) if idx else 0.0
        rows += [r] * len(idx)
        cols += idx
        vals += [v] * len(idx)
    return csr_matrix((vals, (rows, cols)), shape=(len(texts), N_BUCKETS), dtype=np.float64)


def prf(pred: list[bool], gold: list[int]) -> str:
    tp = sum(p and g for p, g in zip(pred, gold))
    fp = sum(p and not g for p, g in zip(pred, gold))
    fn = sum((not p) and g for p, g in zip(pred, gold))
    rec = tp / max(1, tp + fn)
    prec = tp / max(1, tp + fp)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    return f"recall {rec:.2f}  precision {prec:.2f}  F1 {f1:.2f}  (fp={fp}, fn={fn})"


def main() -> None:
    train, evals = load("train.jsonl"), load("eval.jsonl")
    Xtr, ytr = featurize([r["text"] for r in train]), np.array([r["label"] for r in train])

    best_c, best = None, -1.0
    for c in (0.3, 1, 3, 10, 30):
        s = cross_val_score(LogisticRegression(C=c, max_iter=2000), Xtr, ytr, cv=5, scoring="f1").mean()
        print(f"C={c:<4} cv-F1={s:.3f}")
        if s > best:
            best_c, best = c, s
    clf = LogisticRegression(C=best_c, max_iter=2000).fit(Xtr, ytr)

    out = ROOT / "rules" / "classifier.bin"
    scale, nnz = Classifier.save(out, clf.coef_[0], float(clf.intercept_[0]))
    print(f"\nC={best_c}: wrote {out} ({out.stat().st_size / 1024:.0f} KB, {nnz} non-zero weights, scale {scale:.5f})")

    # Evaluate with the *quantised* model, exactly as shipped.
    model = Classifier.load(out)
    from dadetector.engine import analyze  # imported late: picks up the new model file

    gold = [r["label"] for r in evals]
    probs = [model.prob(normalize(r["text"])) for r in evals]
    print("\nHeld-out eval (per utterance, hand-written, never trained on):")
    print("  rules only   (score>=10):", prf([analyze(r["text"], use_ml=False).score >= 10 for r in evals], gold))
    print("  classifier   (p>=0.5)   :", prf([p >= 0.5 for p in probs], gold))
    print("  combined     (score>=25):", prf([analyze(r["text"]).score >= 25 for r in evals], gold))
    for lang in ("en", "hl", "hi"):
        sub = [(p, r["label"]) for p, r in zip(probs, evals) if r["lang"] == lang]
        print(f"  classifier [{lang}]       :", prf([p >= 0.5 for p, _ in sub], [g for _, g in sub]))

    misses = [(round(p, 2), r["label"], r["text"]) for p, r in zip(probs, evals) if (p >= 0.5) != bool(r["label"])]
    if misses:
        print("\nClassifier mistakes:")
        for p, y, t in misses:
            print(f"  p={p:<5} gold={y}  {t}")


if __name__ == "__main__":
    main()
