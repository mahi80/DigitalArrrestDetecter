package com.dadetector.guard

import android.os.SystemClock
import uniffi.dad_core.Assessment
import uniffi.dad_core.DetectorSession

/**
 * What the guard currently knows about the phone, built only from notifications and
 * foreground-app changes (no audio, no screen content). All access is synchronized:
 * the notification listener and the accessibility service run on different threads.
 */
object CallState {

    data class ActiveCall(
        val key: String,
        val pkg: String,
        val caller: String,
        val callerKnown: Boolean,
        var isVideo: Boolean,
        val startedAt: Long = SystemClock.elapsedRealtime(),
    ) {
        val minutes: Double get() = (SystemClock.elapsedRealtime() - startedAt) / 60_000.0
        val appName: String get() = appLabel(pkg)
    }

    private var call: ActiveCall? = null
    private val remoteActive = linkedSetOf<String>()       // remote-access sessions with an ongoing notification
    private var screenShare = false

    /** Text sessions per conversation (WhatsApp/SMS/Telegram message previews). */
    private val textSessions = LinkedHashMap<String, DetectorSession>()
    private var lastTextAssessment: Assessment? = null

    @Synchronized fun startCall(c: ActiveCall) {
        if (call?.key == c.key) { call!!.isVideo = call!!.isVideo || c.isVideo; return }
        call = c
    }

    @Synchronized fun markVideo() { call?.isVideo = true }
    @Synchronized fun endCall(key: String) { if (call?.key == key) call = null }
    @Synchronized fun activeCall(): ActiveCall? = call?.copy()

    @Synchronized fun setRemote(name: String, active: Boolean) {
        if (active) remoteActive.add(name) else remoteActive.remove(name)
    }
    @Synchronized fun remoteApps(): List<String> = remoteActive.toList()

    @Synchronized fun setScreenShare(active: Boolean) { screenShare = active }
    @Synchronized fun screenShareActive(): Boolean = screenShare

    /** Feed a message preview into the per-conversation detector session. */
    @Synchronized fun feedText(conversation: String, text: String): Assessment {
        val s = textSessions.getOrPut(conversation) { GuardApp.instance.detector.newSession() }
        // Bound memory: keep at most 32 conversations.
        while (textSessions.size > 32) {
            val oldest = textSessions.keys.first()
            textSessions.remove(oldest)?.destroy()
        }
        return s.feed(text).also { lastTextAssessment = it }
    }

    /** Highest scam score seen in recent messages - used as "call risk" for the payment guard. */
    @Synchronized fun textRiskScore(): Int? = lastTextAssessment?.score?.toInt()

    fun appLabel(pkg: String): String = when {
        pkg.startsWith("com.whatsapp") -> "WhatsApp"
        pkg.contains("telegram") || pkg.contains("challegram") -> "Telegram"
        pkg.startsWith("com.skype") -> "Skype"
        pkg == "org.thoughtcrime.securesms" -> "Signal"
        pkg == "com.google.android.apps.tachyon" -> "Google Meet"
        pkg.startsWith("us.zoom") -> "Zoom"
        else -> "Phone"
    }
}
