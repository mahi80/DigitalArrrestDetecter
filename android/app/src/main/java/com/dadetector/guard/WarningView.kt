package com.dadetector.guard

import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/**
 * Full-screen warning, built in code (no layout inflation, no AndroidX) so it can be used both as
 * an accessibility overlay on top of the UPI app and inside WarningActivity.
 */
object WarningView {

    fun build(ctx: Context, w: WarningModel, onGoBack: () -> Unit, onContinue: () -> Unit): View {
        val bg = when (w.severity) {
            "critical" -> Color.rgb(140, 18, 24)
            "high" -> Color.rgb(170, 70, 20)
            else -> Color.rgb(120, 90, 10)
        }
        val dp = ctx.resources.displayMetrics.density
        fun tv(text: String, size: Float, bold: Boolean = false, alpha: Float = 1f) = TextView(ctx).apply {
            this.text = text
            textSize = size
            setTextColor(Color.WHITE)
            this.alpha = alpha
            if (bold) setTypeface(typeface, Typeface.BOLD)
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(0, (6 * dp).toInt(), 0, (6 * dp).toInt())
        }
        fun button(text: String, onClick: () -> Unit) = Button(ctx).apply {
            this.text = text
            isAllCaps = false
            textSize = 17f
            setOnClickListener { onClick() }
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
                .apply { topMargin = (8 * dp).toInt() }
        }
        fun dial(number: String) {
            ctx.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:$number")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        }

        val col = LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            setPadding((24 * dp).toInt(), (48 * dp).toInt(), (24 * dp).toInt(), (32 * dp).toInt())
        }
        col.addView(tv("⚠️", 56f))
        col.addView(tv(w.titleHi, 26f, bold = true))
        col.addView(tv(w.titleEn, 18f, bold = true, alpha = .9f))
        col.addView(tv(w.messageHi, 18f))
        col.addView(tv(w.messageEn, 15f, alpha = .85f))
        if (w.reasons.isNotEmpty()) {
            col.addView(tv(w.reasons.joinToString("\n") { "• $it" }, 14f, alpha = .8f).apply { gravity = Gravity.START })
        }
        col.addView(tv("1930 · cybercrime.gov.in", 22f, bold = true))

        col.addView(button("📞 1930 पर कॉल करें / Call 1930") { dial("1930") })
        val family = GuardApp.instance.familyNumber
        if (family.isNotBlank()) col.addView(button("👨‍👩‍👧 परिवार को कॉल करें / Call family") { dial(family) })
        col.addView(button("⬅ वापस जाएँ / Go back (safe)") { onGoBack() })

        val cont = button("") { onContinue() }
        col.addView(cont)
        val handler = Handler(Looper.getMainLooper())
        var left = w.coolingSeconds
        fun tick() {
            if (left > 0) {
                cont.isEnabled = false
                cont.text = "रुकिए… $left s / Wait $left s"
                left--
                handler.postDelayed({ tick() }, 1000)
            } else {
                cont.isEnabled = true
                cont.text = "मैं सुरक्षित हूँ, आगे बढ़ें / I'm safe, continue"
            }
        }
        tick()

        return ScrollView(ctx).apply {
            setBackgroundColor(bg)
            isFillViewport = true
            addView(col)
            addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
                override fun onViewAttachedToWindow(v: View) {}
                override fun onViewDetachedFromWindow(v: View) { handler.removeCallbacksAndMessages(null) }
            })
        }
    }
}
