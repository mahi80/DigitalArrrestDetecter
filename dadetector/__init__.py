"""Digital Arrest Detector - real-time detection of India's 'digital arrest' scam calls."""

from .engine import Assessment, CallSession, RiskLevel, analyze
from .upi_guard import Decision, GuardResult, PaymentContext, check_payment

__all__ = [
    "Assessment",
    "CallSession",
    "RiskLevel",
    "analyze",
    "Decision",
    "GuardResult",
    "PaymentContext",
    "check_payment",
]
__version__ = "0.1.0"
