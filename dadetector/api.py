"""FastAPI service: REST + WebSocket for streaming call transcripts, plus the demo page.

Run:  uvicorn dadetector.api:app --reload
"""

from __future__ import annotations

import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, llm_judge, samples
from .engine import CallSession, analyze
from .upi_guard import PaymentContext, check_payment

STATIC = Path(__file__).parent / "static"
SESSION_TTL_S = 2 * 60 * 60
MAX_SESSIONS = 10_000

app = FastAPI(
    title="Digital Arrest Detector",
    version=__version__,
    description="Real-time detection of 'digital arrest' scam calls (English / Hindi / Hinglish) and a UPI payment guard.",
)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_sessions: dict[str, CallSession] = {}


def _gc_sessions() -> None:
    now = time.time()
    for sid in [k for k, s in _sessions.items() if now - s.updated_at > SESSION_TTL_S]:
        _sessions.pop(sid, None)
    while len(_sessions) > MAX_SESSIONS:
        oldest = min(_sessions, key=lambda k: _sessions[k].updated_at)
        _sessions.pop(oldest)


def _get(sid: str) -> CallSession:
    s = _sessions.get(sid)
    if not s:
        raise HTTPException(404, "session not found or expired")
    return s


class TextIn(BaseModel):
    text: str = Field(..., max_length=20_000)


class PaymentIn(BaseModel):
    amount: float = Field(..., gt=0)
    payee_vpa: str = ""
    payee_is_new: bool = False
    is_collect_request: bool = False
    remark: str = ""
    on_active_call: bool = False
    caller_in_contacts: bool = True
    call_duration_min: float = 0
    is_video_call: bool = False
    screen_share_active: bool = False
    running_apps: list[str] = []
    user_avg_txn_amount: float | None = None
    local_hour: int | None = Field(None, ge=0, le=23)
    session_id: str | None = Field(None, description="Live call session to pull the call risk score from")


async def _assess(session: CallSession, text: str) -> dict:
    a = session.feed(text)
    out = a.to_dict()
    if llm_judge.enabled() and (a.new_hits or a.chunks_seen % 5 == 0):
        verdict = await llm_judge.judge(session.transcript)
        out["llm_verdict"] = verdict
        out["rule_score"] = a.score
        out["score"] = llm_judge.blend(a.score, verdict)
    out["session_id"] = session.session_id
    return out


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "llm": llm_judge.enabled(), "sessions": len(_sessions)}


@app.post("/api/analyze")
def analyze_text(body: TextIn) -> dict:
    """One-shot analysis of a full transcript."""
    return analyze(body.text).to_dict()


@app.post("/api/sessions")
def create_session() -> dict:
    _gc_sessions()
    sid = uuid.uuid4().hex
    _sessions[sid] = CallSession(sid)
    return {"session_id": sid}


@app.post("/api/sessions/{sid}/chunks")
async def add_chunk(sid: str, body: TextIn) -> dict:
    return await _assess(_get(sid), body.text)


@app.get("/api/sessions/{sid}")
def get_session(sid: str) -> dict:
    s = _get(sid)
    return {"session_id": sid, "transcript": s.transcript, "assessment": s.last.to_dict() if s.last else None}


@app.delete("/api/sessions/{sid}")
def end_session(sid: str) -> dict:
    _sessions.pop(sid, None)
    return {"ended": sid}


@app.websocket("/ws/call")
async def ws_call(ws: WebSocket) -> None:
    """Stream transcript chunks: send {"text": "..."}; receive an assessment per chunk.
    Send {"reset": true} to start a new call."""
    await ws.accept()
    _gc_sessions()
    sid = uuid.uuid4().hex
    _sessions[sid] = session = CallSession(sid)
    await ws.send_json({"session_id": sid, "event": "ready"})
    try:
        while True:
            msg = await ws.receive_json()
            if msg.get("reset"):
                _sessions.pop(sid, None)
                sid = uuid.uuid4().hex
                _sessions[sid] = session = CallSession(sid)
                await ws.send_json({"session_id": sid, "event": "ready"})
                continue
            text = str(msg.get("text", ""))[:20_000]
            if text.strip():
                await ws.send_json({"event": "assessment", **(await _assess(session, text))})
    except WebSocketDisconnect:
        pass


@app.post("/api/upi/check")
def upi_check(body: PaymentIn) -> dict:
    data = body.model_dump()
    sid = data.pop("session_id")
    call_score = None
    if sid and (s := _sessions.get(sid)) and s.last:
        call_score = s.last.score
        data["on_active_call"] = True
    result = check_payment(PaymentContext(**data, call_risk_score=call_score))
    return {**result.to_dict(), "call_risk_score": call_score}


@app.get("/api/samples")
def get_samples() -> dict:
    return {
        "scam_hinglish": samples.SCAM_HINGLISH,
        "scam_hindi": samples.SCAM_DEVANAGARI,
        "scam_english": samples.SCAM_ENGLISH,
        "benign": samples.BENIGN,
    }
