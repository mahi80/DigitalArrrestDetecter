package com.dadetector.guard

import android.content.Intent
import uniffi.dad_core.Assessment
import uniffi.dad_core.Decision
import uniffi.dad_core.GuardResult
import uniffi.dad_core.RiskLevel

/** Everything a warning screen needs; serialisable into an Intent. */
data class WarningModel(
    val severity: String,          // caution | high | critical
    val titleHi: String,
    val titleEn: String,
    val messageHi: String,
    val messageEn: String,
    val reasons: List<String>,
    val coolingSeconds: Int,
) {
    fun writeTo(i: Intent) {
        i.putExtra("sev", severity).putExtra("thi", titleHi).putExtra("ten", titleEn)
            .putExtra("mhi", messageHi).putExtra("men", messageEn)
            .putStringArrayListExtra("reasons", ArrayList(reasons)).putExtra("cool", coolingSeconds)
    }

    companion object {
        fun readFrom(i: Intent) = WarningModel(
            severity = i.getStringExtra("sev") ?: "high",
            titleHi = i.getStringExtra("thi").orEmpty(),
            titleEn = i.getStringExtra("ten").orEmpty(),
            messageHi = i.getStringExtra("mhi").orEmpty(),
            messageEn = i.getStringExtra("men").orEmpty(),
            reasons = i.getStringArrayListExtra("reasons") ?: emptyList(),
            coolingSeconds = i.getIntExtra("cool", 0),
        )

        fun fromAssessment(a: Assessment, source: String) = WarningModel(
            severity = if (a.level == RiskLevel.CRITICAL) "critical" else "high",
            titleHi = "डिजिटल अरेस्ट धोखाधड़ी की आशंका",
            titleEn = "Possible digital arrest scam",
            messageHi = a.adviceHi,
            messageEn = a.adviceEn,
            reasons = listOf(source) + a.hits.filter { it.stage != "awareness" }.map { it.description },
            coolingSeconds = 0,
        )

        fun fromGuard(g: GuardResult) = WarningModel(
            severity = when (g.decision) {
                Decision.STOP -> "critical"
                Decision.HOLD -> "high"
                else -> "caution"
            },
            titleHi = when (g.decision) {
                Decision.STOP -> "रुकिए! यह भुगतान धोखाधड़ी हो सकता है"
                Decision.HOLD -> "भुगतान से पहले रुकिए"
                else -> "भुगतान से पहले जाँचें"
            },
            titleEn = when (g.decision) {
                Decision.STOP -> "Stop! This payment looks like a scam"
                Decision.HOLD -> "Pause before you pay"
                else -> "Check before you pay"
            },
            messageHi = g.messageHi,
            messageEn = g.messageEn,
            reasons = g.reasons,
            // STOP gets a longer forced pause than the engine's HOLD timer.
            coolingSeconds = if (g.decision == Decision.STOP) 60 else g.coolingOffSeconds.toInt(),
        )
    }
}
