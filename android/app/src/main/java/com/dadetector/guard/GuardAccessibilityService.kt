package com.dadetector.guard

import android.accessibilityservice.AccessibilityService
import android.graphics.PixelFormat
import android.os.SystemClock
import android.view.View
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import uniffi.dad_core.Decision
import uniffi.dad_core.GuardResult
import uniffi.dad_core.PaymentContext
import uniffi.dad_core.checkPaymentFfi
import java.util.Calendar

/**
 * Listens only for "which app is in front" (TYPE_WINDOW_STATE_CHANGED, canRetrieveWindowContent=false).
 * When a UPI / bank app comes to the front while the phone looks like it is in a digital-arrest
 * situation, runs the Rust payment guard and covers the app with a warning overlay.
 */
class GuardAccessibilityService : AccessibilityService() {

    private var overlay: View? = null
    private val remoteSeenAt = HashMap<String, Long>()     // remote apps seen in the foreground
    private var lastShownKey: String? = null
    private var lastShownAt = 0L

    override fun onAccessibilityEvent(event: AccessibilityEvent) {
        if (event.eventType != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) return
        val pkg = event.packageName?.toString() ?: return
        if (pkg == packageName || overlay != null) return

        KnownApps.REMOTE_APPS[pkg]?.let { remoteSeenAt[it] = SystemClock.elapsedRealtime() }
        if (pkg !in KnownApps.PAYMENT_APPS) return

        val result = evaluate() ?: return
        if (result.decision == Decision.ALLOW) return

        // Don't nag: one warning per call (or per 3 minutes without a call) and payment app.
        val key = "${CallState.activeCall()?.key}|$pkg|${result.decision}"
        val now = SystemClock.elapsedRealtime()
        if (key == lastShownKey && now - lastShownAt < 3 * 60_000) return
        lastShownKey = key
        lastShownAt = now

        if (result.decision == Decision.WARN) Alerts.payment(this, result) else showOverlay(result)
    }

    /** Null when nothing about the current situation is suspicious - no need to run the guard. */
    private fun evaluate(): GuardResult? {
        val call = CallState.activeCall()
        val now = SystemClock.elapsedRealtime()
        remoteSeenAt.entries.removeIf { now - it.value > 30 * 60_000 }
        val remote = (CallState.remoteApps() + remoteSeenAt.keys).distinct()
        val screenShare = CallState.screenShareActive()
        val textRisk = CallState.textRiskScore()
        if (call == null && remote.isEmpty() && !screenShare && (textRisk ?: 0) < 50) return null

        val ctx = PaymentContext(
            amount = 0.0, // amount is not visible to us; the decision rests on context
            payeeVpa = "",
            payeeIsNew = false,
            isCollectRequest = false,
            remark = "",
            onActiveCall = call != null,
            callerInContacts = call?.callerKnown ?: true,
            callDurationMin = call?.minutes ?: 0.0,
            isVideoCall = call?.isVideo ?: false,
            screenShareActive = screenShare,
            runningApps = remote,
            userAvgTxnAmount = null,
            callRiskScore = textRisk?.coerceIn(0, 100)?.toUByte(),
            localHour = Calendar.getInstance().get(Calendar.HOUR_OF_DAY).toUByte(),
        )
        return checkPaymentFfi(ctx)
    }

    private fun showOverlay(g: GuardResult) {
        val wm = getSystemService(WindowManager::class.java)
        val view = WarningView.build(
            this, WarningModel.fromGuard(g),
            onGoBack = { removeOverlay(); performGlobalAction(GLOBAL_ACTION_HOME) },
            onContinue = { removeOverlay() },
        )
        val lp = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.OPAQUE,
        )
        try {
            wm.addView(view, lp)
            overlay = view
        } catch (_: Exception) {
            Alerts.payment(this, g) // fall back to a notification
        }
    }

    private fun removeOverlay() {
        overlay?.let { v -> try { getSystemService(WindowManager::class.java).removeView(v) } catch (_: Exception) {} }
        overlay = null
    }

    override fun onInterrupt() {}

    override fun onDestroy() {
        removeOverlay()
        super.onDestroy()
    }
}
