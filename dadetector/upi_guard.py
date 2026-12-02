"""UPI intent guard: decides whether a payment should go through, be delayed, or be stopped,
based on *context* around the payment rather than the payment alone.

Designed to be called by a bank / UPI app right before the PIN screen.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from .engine import normalize

REMOTE_ACCESS_APPS = {
    "anydesk", "teamviewer", "rustdesk", "quicksupport", "airdroid", "ammyy",
    "supremo", "zoho assist", "chrome remote desktop", "splashtop",
}

SUSPICIOUS_REMARKS = re.compile(
    r"\b(?:verification|verify|rbi|safe account|security deposit|refund|refundable|bail|"
    r"case|settlement|clearance|cbi|police|court|customs|penalty|fine|noc)\b",
    re.IGNORECASE,
)


class Decision(str, Enum):
    ALLOW = "allow"
    WARN = "warn"  # show warning, user can continue
    HOLD = "hold"  # mandatory cooling-off timer before PIN entry
    STOP = "stop"  # strongly recommend cancelling; require explicit override + family/bank callback


@dataclass
class PaymentContext:
    amount: float
    payee_vpa: str = ""
    payee_is_new: bool = False
    is_collect_request: bool = False
    remark: str = ""
    on_active_call: bool = False
    caller_in_contacts: bool = True
    call_duration_min: float = 0.0
    is_video_call: bool = False
    screen_share_active: bool = False
    running_apps: list[str] = field(default_factory=list)
    user_avg_txn_amount: float | None = None
    call_risk_score: int | None = None  # from CallSession, if the call is being analysed
    local_hour: int | None = None


@dataclass
class GuardResult:
    decision: Decision
    risk_points: int
    reasons: list[str]
    cooling_off_seconds: int
    message_en: str
    message_hi: str

    def to_dict(self) -> dict:
        return {
            "decision": self.decision.value,
            "risk_points": self.risk_points,
            "reasons": self.reasons,
            "cooling_off_seconds": self.cooling_off_seconds,
            "message": {"en": self.message_en, "hi": self.message_hi},
        }


def check_payment(ctx: PaymentContext) -> GuardResult:
    pts = 0
    reasons: list[str] = []

    def add(p: int, why: str) -> None:
        nonlocal pts
        pts += p
        reasons.append(why)

    remote = {a for a in (normalize(x) for x in ctx.running_apps) if a in REMOTE_ACCESS_APPS}
    if ctx.screen_share_active:
        add(40, "Screen is being shared while making a payment")
    if remote:
        add(35, f"Remote-access app running: {', '.join(sorted(remote))}")

    if ctx.on_active_call:
        if not ctx.caller_in_contacts:
            add(25, "You are on a call with an unknown number")
        else:
            add(8, "You are on a call while paying")
        if ctx.is_video_call:
            add(10, "Payment during a video call")
        if ctx.call_duration_min >= 30:
            add(15, f"Call has lasted {int(ctx.call_duration_min)} minutes (long calls are a scam pattern)")

    if ctx.call_risk_score is not None:
        if ctx.call_risk_score >= 75:
            add(80, f"Live call analysis: digital-arrest risk {ctx.call_risk_score}/100")
        elif ctx.call_risk_score >= 50:
            add(35, f"Live call analysis: high scam risk {ctx.call_risk_score}/100")
        elif ctx.call_risk_score >= 25:
            add(12, f"Live call analysis: some scam signals ({ctx.call_risk_score}/100)")

    if ctx.is_collect_request:
        add(15, "This is a collect request - you are SENDING money, not receiving it")
    if ctx.payee_is_new:
        add(10, "First payment to this payee")
    if ctx.remark and SUSPICIOUS_REMARKS.search(ctx.remark):
        add(20, f"Payment note looks like a scam reason: '{ctx.remark}'")

    if ctx.user_avg_txn_amount and ctx.amount >= 5 * ctx.user_avg_txn_amount and ctx.amount >= 10_000:
        add(15, f"Amount is {ctx.amount / ctx.user_avg_txn_amount:.0f}x your usual payment")
    elif ctx.amount >= 1_00_000:
        add(10, "Large amount (≥ ₹1,00,000)")

    if ctx.local_hour is not None and (ctx.local_hour >= 23 or ctx.local_hour < 6):
        add(5, "Unusual hour")

    if pts >= 80:
        decision, cool = Decision.STOP, 0
        en = ("Payment stopped for your safety. This matches a 'digital arrest' / remote-access scam. "
              "No government agency asks for money on a call. Call 1930 if you are being pressured.")
        hi = ("आपकी सुरक्षा के लिए भुगतान रोका गया। यह 'डिजिटल अरेस्ट' / रिमोट-एक्सेस धोखाधड़ी जैसा है। "
              "कोई सरकारी एजेंसी कॉल पर पैसे नहीं माँगती। दबाव डाला जा रहा है तो 1930 पर कॉल करें।")
    elif pts >= 45:
        decision, cool = Decision.HOLD, 120
        en = "Wait 2 minutes. Hang up the call and talk to a family member before paying."
        hi = "2 मिनट रुकिए। कॉल काटिए और भुगतान से पहले परिवार के किसी सदस्य से बात कीजिए।"
    elif pts >= 20:
        decision, cool = Decision.WARN, 0
        en = "Check before paying: do you know this person, and did YOU start this payment?"
        hi = "भुगतान से पहले जाँचें: क्या आप इस व्यक्ति को जानते हैं, और क्या यह भुगतान आपने खुद शुरू किया?"
    else:
        decision, cool = Decision.ALLOW, 0
        en, hi = "Looks normal.", "सामान्य लग रहा है।"

    return GuardResult(decision, pts, reasons, cool, en, hi)
