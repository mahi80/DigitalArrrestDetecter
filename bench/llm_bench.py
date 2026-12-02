"""Benchmark a small LLM as a scam judge on the held-out eval set (data/eval.jsonl).

Talks to any OpenAI-compatible server (llama.cpp / bitnet.cpp `llama-server`).
Reports precision / recall / F1 overall and per language, latency, and the server's
peak RSS (if --pid is given, read from /proc/<pid>/status VmHWM).

    python bench/llm_bench.py --url http://127.0.0.1:8080 --name qwen3-0.6b --pid 1234
    python bench/llm_bench.py --baseline            # rules + classifier, for comparison
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SYSTEM = (
    "You detect phone scams in India. A 'digital arrest' scam: the caller pretends to be police, CBI, ED, "
    "customs, TRAI, RBI or a courier; accuses the listener of a crime (drugs parcel, money laundering, Aadhaar "
    "misuse); keeps them on a video call and tells them to keep it secret; and asks them to move money for "
    "'verification'. Text may be English, Hindi or Hinglish.\n"
    "Is the given line something a scammer would say during such a call? People discussing scams, real "
    "deliveries, family money transfers and genuine police or bank formalities are NOT scams.\n"
    'Answer with JSON only: {"scam": true or false, "confidence": number between 0 and 1}'
)


def load_eval() -> list[dict]:
    p = ROOT / "data" / "eval.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def parse(content: str) -> tuple[bool | None, float]:
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.S)
    m = re.search(r"\{.*?\}", content, flags=re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            v = d.get("scam", d.get("is_scam"))
            if isinstance(v, bool):
                return v, float(d.get("confidence", 0.5))
        except (ValueError, TypeError):
            pass
    low = content.lower()
    if re.search(r'"?scam"?\s*:\s*true|\byes\b', low):
        return True, 0.5
    if re.search(r'"?scam"?\s*:\s*false|\bno\b', low):
        return False, 0.5
    return None, 0.0


def peak_rss_mb(pid: int | None) -> float | None:
    if not pid:
        return None
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) / 1024
    except OSError:
        return None
    return None


def metrics(rows: list[tuple[bool | None, int, str]]) -> dict:
    out = {}
    for lang in ("all", "en", "hl", "hi"):
        sub = [(p, g) for p, g, l in rows if lang == "all" or l == lang]
        tp = sum(1 for p, g in sub if p and g)
        fp = sum(1 for p, g in sub if p and not g)
        fn = sum(1 for p, g in sub if not p and g)
        prec = tp / max(1, tp + fp)
        rec = tp / max(1, tp + fn)
        out[lang] = {
            "precision": round(prec, 3),
            "recall": round(rec, 3),
            "f1": round(2 * prec * rec / max(1e-9, prec + rec), 3),
            "unparsed": sum(1 for p, _ in sub if p is None),
        }
    return out


def run_llm(url: str, model: str, pid: int | None, no_think: bool) -> dict:
    rows, lat = [], []
    with httpx.Client(timeout=120) as c:
        for r in load_eval():
            user = r["text"] + (" /no_think" if no_think else "")
            body = {
                "model": model,
                "temperature": 0,
                "max_tokens": 48,
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
            }
            t = time.perf_counter()
            resp = c.post(f"{url.rstrip('/')}/v1/chat/completions", json=body)
            lat.append(time.perf_counter() - t)
            resp.raise_for_status()
            pred, _ = parse(resp.json()["choices"][0]["message"]["content"])
            rows.append((pred, r["label"], r["lang"]))
    return {
        "metrics": metrics(rows),
        "latency_s": {"median": round(statistics.median(lat), 3), "p90": round(sorted(lat)[int(0.9 * len(lat))], 3)},
        "peak_rss_mb": peak_rss_mb(pid),
        "n": len(rows),
    }


def run_baseline(classifier_only: bool) -> dict:
    from dadetector.classifier import default_classifier
    from dadetector.engine import CallSession, normalize

    clf = default_classifier()
    rows, lat = [], []
    for r in load_eval():
        t = time.perf_counter()
        pred = clf.prob(normalize(r["text"])) >= 0.5 if classifier_only else CallSession().feed(r["text"]).score >= 25
        lat.append(time.perf_counter() - t)
        rows.append((pred, r["label"], r["lang"]))
    return {"metrics": metrics(rows), "latency_s": {"median": round(statistics.median(lat), 5)}, "n": len(rows)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--name", default="llm")
    ap.add_argument("--model", default="default")
    ap.add_argument("--pid", type=int)
    ap.add_argument("--no-think", action="store_true", help="append /no_think (Qwen3)")
    ap.add_argument("--baseline", action="store_true", help="rules + classifier engine (score >= 25)")
    ap.add_argument("--classifier", action="store_true", help="classifier alone (p >= 0.5)")
    ap.add_argument("--out")
    a = ap.parse_args()

    if a.baseline or a.classifier:
        res = run_baseline(classifier_only=a.classifier)
        res["name"] = "classifier (256 KB)" if a.classifier else "rules+classifier engine"
    else:
        res = run_llm(a.url, a.model, a.pid, a.no_think)
        res["name"] = a.name
    print(json.dumps(res, indent=2))
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
