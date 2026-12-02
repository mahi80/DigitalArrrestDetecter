use dad_core::{Decision, PaymentContext, check_payment};

#[test]
fn normal_payment_allowed() {
    let r = check_payment(&PaymentContext { amount: 450.0, caller_in_contacts: true, ..Default::default() });
    assert_eq!(r.decision, Decision::Allow);
}

#[test]
fn digital_arrest_context_is_stopped_without_audio() {
    // Unknown WhatsApp video caller, 50 min call, new payee, "verification" note - no audio needed.
    let r = check_payment(&PaymentContext {
        amount: 450_000.0,
        payee_is_new: true,
        remark: "RBI verification".into(),
        on_active_call: true,
        caller_in_contacts: false,
        call_duration_min: 50.0,
        is_video_call: true,
        ..Default::default()
    });
    assert_eq!(r.decision, Decision::Stop, "{:?}", r.reasons);
}

#[test]
fn remote_access_app_triggers_hold() {
    let r = check_payment(&PaymentContext {
        amount: 20_000.0,
        caller_in_contacts: true,
        running_apps: vec!["AnyDesk".into()],
        payee_is_new: true,
        ..Default::default()
    });
    assert_eq!(r.decision, Decision::Hold, "{:?}", r.reasons);
}

#[test]
fn high_call_risk_alone_stops() {
    let r = check_payment(&PaymentContext {
        amount: 5_000.0,
        caller_in_contacts: true, // scammers get saved as contacts too
        on_active_call: true,
        call_risk_score: Some(90),
        ..Default::default()
    });
    assert_eq!(r.decision, Decision::Stop);
}
