from fastapi.testclient import TestClient

from dadetector.api import app
from dadetector.samples import SCAM_HINGLISH

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "Digital Arrest Detector" in client.get("/").text


def test_session_flow_then_upi_uses_live_risk():
    sid = client.post("/api/sessions").json()["session_id"]
    for line in SCAM_HINGLISH:
        a = client.post(f"/api/sessions/{sid}/chunks", json={"text": line}).json()
    assert a["level"] == "critical"
    r = client.post("/api/upi/check", json={"amount": 5000, "session_id": sid}).json()
    assert r["decision"] == "stop" and r["call_risk_score"] >= 75


def test_websocket_stream():
    with client.websocket_connect("/ws/call") as ws:
        assert ws.receive_json()["event"] == "ready"
        for line in SCAM_HINGLISH[:6]:
            ws.send_json({"text": line})
            a = ws.receive_json()
        assert a["level"] in ("high", "critical")
