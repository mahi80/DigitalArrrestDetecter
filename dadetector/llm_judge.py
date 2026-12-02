"""Optional second opinion from an LLM (any OpenAI-compatible endpoint: vLLM, Ollama, Azure OpenAI...).

The rule engine is fast, explainable and works offline; the LLM catches paraphrases the rules
miss. It is OFF unless DAD_LLM_BASE_URL is set. Intended target: a small on-device / self-hosted
model (e.g. a quantised Qwen fine-tuned for scam detection).

Env vars:
    DAD_LLM_BASE_URL   e.g. http://localhost:8001/v1
    DAD_LLM_MODEL      e.g. qwen3-8b-security
    DAD_LLM_API_KEY    optional
"""

from __future__ import annotations

import json
import os

import httpx

SYSTEM_PROMPT = """You are a fraud-detection assistant for Indian phone and video calls.
Decide whether the transcript is a "digital arrest" scam: a caller impersonating police/CBI/ED/
customs/TRAI/courier, accusing the victim of a crime (drugs parcel, money laundering, Aadhaar misuse),
isolating them (stay on video call, tell no one) and demanding money "for verification" or a
"refundable" deposit. Transcripts may be English, Hindi (Devanagari) or Hinglish and may be noisy.
Reply with JSON only: {"is_scam": bool, "confidence": 0-1, "stage": "none|impersonation|accusation|isolation|extraction", "reason": "<one sentence>"}"""


def enabled() -> bool:
    return bool(os.getenv("DAD_LLM_BASE_URL"))


async def judge(transcript: str, timeout: float = 8.0) -> dict | None:
    """Return the LLM verdict dict, or None if disabled / failed (never raises)."""
    base = os.getenv("DAD_LLM_BASE_URL")
    if not base:
        return None
    headers = {}
    if key := os.getenv("DAD_LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {key}"
    payload = {
        "model": os.getenv("DAD_LLM_MODEL", "default"),
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": transcript[-6000:]},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(f"{base.rstrip('/')}/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"]
            start, end = content.find("{"), content.rfind("}")
            return json.loads(content[start : end + 1])
    except Exception as exc:  # noqa: BLE001 - the detector must keep working without the LLM
        return {"error": f"{type(exc).__name__}: {exc}"}


def blend(rule_score: int, verdict: dict | None) -> int:
    """Combine rule score with LLM verdict. The LLM can raise the score, and lower it only modestly."""
    if not verdict or "is_scam" not in verdict:
        return rule_score
    conf = float(verdict.get("confidence", 0.5))
    llm_score = round(100 * conf) if verdict["is_scam"] else round(100 * (1 - conf))
    if llm_score > rule_score:
        return round(0.4 * rule_score + 0.6 * llm_score)
    return max(rule_score - 10, round(0.8 * rule_score + 0.2 * llm_score))
