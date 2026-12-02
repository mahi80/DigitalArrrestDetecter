from dadetector import Decision, PaymentContext, check_payment


def test_normal_payment_allowed():
    assert check_payment(PaymentContext(amount=450)).decision is Decision.ALLOW


def test_digital_arrest_context_stopped_without_audio():
    r = check_payment(PaymentContext(
        amount=450_000, payee_is_new=True, remark="RBI verification", on_active_call=True,
        caller_in_contacts=False, call_duration_min=50, is_video_call=True))
    assert r.decision is Decision.STOP, r.reasons


def test_remote_access_app_holds():
    r = check_payment(PaymentContext(amount=20_000, running_apps=["AnyDesk"], payee_is_new=True))
    assert r.decision is Decision.HOLD
    assert r.cooling_off_seconds == 120
