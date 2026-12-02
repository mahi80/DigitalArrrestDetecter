//! UPI intent guard. Mirrors `dadetector/upi_guard.py`.
//!
//! Called by the app (or a bank app embedding the SDK) right before the UPI PIN screen. It works
//! purely on *context* - no call audio needed - which is what makes it possible on stock Android
//! and iOS where third-party apps cannot hear WhatsApp / Telegram / phone calls.

use std::sync::LazyLock;

use regex::{Regex, RegexBuilder};
use serde::{Deserialize, Serialize};

use crate::engine::normalize;

const REMOTE_ACCESS_APPS: &[&str] = &[
    "anydesk", "teamviewer", "rustdesk", "quicksupport", "airdroid", "ammyy", "supremo",
    "zoho assist", "chrome remote desktop", "splashtop",
];

static SUSPICIOUS_REMARK: LazyLock<Regex> = LazyLock::new(|| {
    RegexBuilder::new(
        r"\b(?:verification|verify|rbi|safe account|security deposit|refund|refundable|bail|case|settlement|clearance|cbi|police|court|customs|penalty|fine|noc)\b",
    )
    .case_insensitive(true)
    .build()
    .unwrap()
});

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
#[cfg_attr(feature = "ffi", derive(uniffi::Enum))]
pub enum Decision {
    /// Looks normal.
    Allow,
    /// Show a warning; user may continue.
    Warn,
    /// Mandatory cooling-off timer before PIN entry.
    Hold,
    /// Strongly recommend cancelling; require explicit override + family/bank callback.
    Stop,
}

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
#[cfg_attr(feature = "ffi", derive(uniffi::Record))]
pub struct PaymentContext {
    pub amount: f64,
    pub payee_vpa: String,
    pub payee_is_new: bool,
    pub is_collect_request: bool,
    pub remark: String,
    pub on_active_call: bool,
    pub caller_in_contacts: bool,
    pub call_duration_min: f64,
    pub is_video_call: bool,
    pub screen_share_active: bool,
    pub running_apps: Vec<String>,
    pub user_avg_txn_amount: Option<f64>,
    /// From a live `CallSession`, when the call content is available (OEM / speaker mode).
    pub call_risk_score: Option<u8>,
    pub local_hour: Option<u8>,
}

#[derive(Debug, Clone, Serialize)]
#[cfg_attr(feature = "ffi", derive(uniffi::Record))]
pub struct GuardResult {
    pub decision: Decision,
    pub risk_points: u32,
    pub reasons: Vec<String>,
    pub cooling_off_seconds: u32,
    pub message_en: String,
    pub message_hi: String,
}

fn fmt_amount_ratio(amount: f64, avg: f64) -> String {
    format!("{:.0}", amount / avg)
}

pub fn check_payment(ctx: &PaymentContext) -> GuardResult {
    let mut pts: u32 = 0;
    let mut reasons: Vec<String> = Vec::new();
    let mut add = |p: u32, why: String| {
        pts += p;
        reasons.push(why);
    };

    let mut remote: Vec<String> = ctx
        .running_apps
        .iter()
        .map(|a| normalize(a))
        .filter(|a| REMOTE_ACCESS_APPS.contains(&a.as_str()))
        .collect();
    remote.sort();
    remote.dedup();

    if ctx.screen_share_active {
        add(40, "Screen is being shared while making a payment".into());
    }
    if !remote.is_empty() {
        add(35, format!("Remote-access app running: {}", remote.join(", ")));
    }

    if ctx.on_active_call {
        if !ctx.caller_in_contacts {
            add(25, "You are on a call with an unknown number".into());
        } else {
            add(8, "You are on a call while paying".into());
        }
        if ctx.is_video_call {
            add(10, "Payment during a video call".into());
        }
        if ctx.call_duration_min >= 30.0 {
            add(
                15,
                format!(
                    "Call has lasted {} minutes (long calls are a scam pattern)",
                    ctx.call_duration_min as u32
                ),
            );
        }
    }

    if let Some(s) = ctx.call_risk_score {
        if s >= 75 {
            add(80, format!("Live call analysis: digital-arrest risk {s}/100"));
        } else if s >= 50 {
            add(35, format!("Live call analysis: high scam risk {s}/100"));
        } else if s >= 25 {
            add(12, format!("Live call analysis: some scam signals ({s}/100)"));
        }
    }

    if ctx.is_collect_request {
        add(15, "This is a collect request - you are SENDING money, not receiving it".into());
    }
    if ctx.payee_is_new {
        add(10, "First payment to this payee".into());
    }
    if !ctx.remark.is_empty() && SUSPICIOUS_REMARK.is_match(&ctx.remark) {
        add(20, format!("Payment note looks like a scam reason: '{}'", ctx.remark));
    }

    match ctx.user_avg_txn_amount {
        Some(avg) if avg > 0.0 && ctx.amount >= 5.0 * avg && ctx.amount >= 10_000.0 => add(
            15,
            format!("Amount is {}x your usual payment", fmt_amount_ratio(ctx.amount, avg)),
        ),
        _ if ctx.amount >= 100_000.0 => add(10, "Large amount (≥ ₹1,00,000)".into()),
        _ => {}
    }

    if let Some(h) = ctx.local_hour {
        if h >= 23 || h < 6 {
            add(5, "Unusual hour".into());
        }
    }

    let (decision, cool, en, hi) = if pts >= 80 {
        (
            Decision::Stop,
            0,
            "Payment stopped for your safety. This matches a 'digital arrest' / remote-access scam. No government agency asks for money on a call. Call 1930 if you are being pressured.",
            "आपकी सुरक्षा के लिए भुगतान रोका गया। यह 'डिजिटल अरेस्ट' / रिमोट-एक्सेस धोखाधड़ी जैसा है। कोई सरकारी एजेंसी कॉल पर पैसे नहीं माँगती। दबाव डाला जा रहा है तो 1930 पर कॉल करें।",
        )
    } else if pts >= 45 {
        (
            Decision::Hold,
            120,
            "Wait 2 minutes. Hang up the call and talk to a family member before paying.",
            "2 मिनट रुकिए। कॉल काटिए और भुगतान से पहले परिवार के किसी सदस्य से बात कीजिए।",
        )
    } else if pts >= 20 {
        (
            Decision::Warn,
            0,
            "Check before paying: do you know this person, and did YOU start this payment?",
            "भुगतान से पहले जाँचें: क्या आप इस व्यक्ति को जानते हैं, और क्या यह भुगतान आपने खुद शुरू किया?",
        )
    } else {
        (Decision::Allow, 0, "Looks normal.", "सामान्य लग रहा है।")
    };

    GuardResult {
        decision,
        risk_points: pts,
        reasons,
        cooling_off_seconds: cool,
        message_en: en.into(),
        message_hi: hi.into(),
    }
}
