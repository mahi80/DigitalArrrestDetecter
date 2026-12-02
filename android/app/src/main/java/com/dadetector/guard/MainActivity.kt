package com.dadetector.guard

import android.Manifest
import android.app.Activity
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.text.InputType
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import uniffi.dad_core.PaymentContext
import uniffi.dad_core.RiskLevel
import uniffi.dad_core.checkPaymentFfi

/** Setup + status screen. Plain framework views keep the APK and RAM small. */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private val handler = Handler(Looper.getMainLooper())
    private val dp by lazy { resources.displayMetrics.density }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding((20 * dp).toInt(), (28 * dp).toInt(), (20 * dp).toInt(), (28 * dp).toInt())
        }
        setContentView(ScrollView(this).apply { addView(root) })
    }

    override fun onResume() {
        super.onResume()
        render()
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        super.onDestroy()
    }

    private fun render() {
        root.removeAllViews()
        text("🛡️ " + getString(R.string.app_name), 24f, bold = true)
        text("डिजिटल अरेस्ट और रिमोट-एक्सेस धोखाधड़ी से सुरक्षा। कॉल और मैसेज की जानकारी फ़ोन से बाहर नहीं जाती।\nProtects against digital-arrest and remote-access scams. Nothing leaves your phone.", 14f, muted = true)

        section("Protection / सुरक्षा")
        status(
            "Call & message watch / कॉल निगरानी",
            notificationAccess(),
            "Enable",
        ) { startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) }
        status(
            "Payment shield / भुगतान सुरक्षा",
            accessibilityOn(),
            "Enable",
        ) { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        if (!accessibilityOn() && Build.VERSION.SDK_INT >= 33) {
            text("If Android blocks it: App info → ⋮ → \"Allow restricted settings\", then try again.", 12f, muted = true)
        }
        status(
            "Know saved contacts / संपर्क पहचान",
            granted(Manifest.permission.READ_CONTACTS),
            "Allow",
        ) { requestPermissions(arrayOf(Manifest.permission.READ_CONTACTS), 1) }
        if (Build.VERSION.SDK_INT >= 33) {
            status(
                "Alerts / चेतावनी",
                granted(Manifest.permission.POST_NOTIFICATIONS),
                "Allow",
            ) { requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2) }
        }

        val installedRemote = KnownApps.REMOTE_APPS.filterKeys { installed(it) }.values.distinct()
        if (installedRemote.isNotEmpty()) {
            section("⚠️ Remote-access apps installed")
            text(
                "${installedRemote.joinToString()} — इनसे कोई और आपका फ़ोन चला सकता है। अगर किसी कॉल करने वाले ने इंस्टॉल करवाया है, तो तुरंत हटाएँ।\n" +
                    "These let someone else control your phone. If a caller asked you to install one, uninstall it now.",
                14f,
            )
        }

        section("Now / अभी")
        val call = CallState.activeCall()
        text(
            if (call == null) "No call in progress." else
                "${call.appName} ${if (call.isVideo) "video" else "voice"} call · ${call.caller} · " +
                    "${if (call.callerKnown) "saved contact" else "UNKNOWN number"} · ${call.minutes.toInt()} min",
            15f,
        )

        section("Family number / परिवार का नंबर")
        text("Shown as a one-tap call button on every warning.", 12f, muted = true)
        val input = EditText(this).apply {
            setText(GuardApp.instance.familyNumber)
            inputType = InputType.TYPE_CLASS_PHONE
            hint = "+91…"
        }
        root.addView(input)
        button("Save") { GuardApp.instance.familyNumber = input.text.toString(); render() }

        section("Try it / आज़माएँ")
        val out = text("", 14f)
        button("▶ Simulate a digital-arrest call") { simulateCall(out) }
        button("▶ Simulate a risky payment") { simulatePayment() }

        text("\nRules v${GuardApp.instance.detector.rulesVersion()} · 1930 · cybercrime.gov.in", 12f, muted = true)
    }

    private fun simulateCall(out: TextView) {
        val session = GuardApp.instance.detector.newSession()
        out.text = ""
        Samples.SCAM_CALL.forEachIndexed { i, line ->
            handler.postDelayed({
                val a = session.feed(line)
                out.append("${a.score.toInt().toString().padStart(3)}  ${a.level.name.padEnd(8)}  ${line.take(48)}…\n")
                if (a.shouldAlert && a.level == RiskLevel.CRITICAL) {
                    val w = WarningModel.fromAssessment(a, source = "Demo call")
                    startActivity(Intent(this, WarningActivity::class.java).also { w.writeTo(it) })
                }
                if (i == Samples.SCAM_CALL.lastIndex) session.destroy()
            }, 700L * (i + 1))
        }
    }

    private fun simulatePayment() {
        val g = checkPaymentFfi(
            PaymentContext(
                amount = 250000.0, payeeVpa = "", payeeIsNew = true, isCollectRequest = false,
                remark = "RBI verification", onActiveCall = true, callerInContacts = false,
                callDurationMin = 45.0, isVideoCall = true, screenShareActive = false,
                runningApps = emptyList(), userAvgTxnAmount = null, callRiskScore = null, localHour = null,
            ),
        )
        startActivity(Intent(this, WarningActivity::class.java).also { WarningModel.fromGuard(g).writeTo(it) })
    }

    // ---------------------------------------------------------------- checks
    private fun granted(p: String) = checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED

    private fun notificationAccess(): Boolean {
        val flat = Settings.Secure.getString(contentResolver, "enabled_notification_listeners") ?: return false
        val me = ComponentName(this, CallNotificationListener::class.java).flattenToString()
        return flat.split(':').any { it == me }
    }

    private fun accessibilityOn(): Boolean {
        val flat = Settings.Secure.getString(contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES) ?: return false
        val me = ComponentName(this, GuardAccessibilityService::class.java)
        return flat.split(':').any { ComponentName.unflattenFromString(it) == me }
    }

    private fun installed(pkg: String) = try {
        packageManager.getPackageInfo(pkg, 0); true
    } catch (_: PackageManager.NameNotFoundException) { false }

    // ---------------------------------------------------------------- tiny view helpers
    private fun text(s: String, size: Float, bold: Boolean = false, muted: Boolean = false): TextView =
        TextView(this).apply {
            text = s
            textSize = size
            if (bold) setTypeface(typeface, Typeface.BOLD)
            if (muted) alpha = 0.7f
            setPadding(0, (4 * dp).toInt(), 0, (4 * dp).toInt())
        }.also { root.addView(it) }

    private fun section(title: String) {
        text(title, 13f, bold = true).apply { setPadding(0, (18 * dp).toInt(), 0, (4 * dp).toInt()); isAllCaps = true }
    }

    private fun button(label: String, onClick: () -> Unit) {
        root.addView(Button(this).apply { text = label; isAllCaps = false; setOnClickListener { onClick() } })
    }

    private fun status(label: String, ok: Boolean, action: String, onClick: () -> Unit) {
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        row.addView(
            TextView(this).apply {
                text = (if (ok) "✅  " else "⭕  ") + label
                textSize = 15f
                layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
            },
        )
        if (!ok) row.addView(Button(this).apply { text = action; isAllCaps = false; setOnClickListener { onClick() } })
        else row.addView(TextView(this).apply { text = "On"; setTextColor(Color.rgb(47, 182, 124)) })
        root.addView(row)
    }

}
