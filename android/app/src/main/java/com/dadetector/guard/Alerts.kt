package com.dadetector.guard

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import uniffi.dad_core.Assessment
import uniffi.dad_core.GuardResult

object Alerts {
    private const val CHANNEL = "scam_alerts"
    private var nextId = 100

    fun createChannel(ctx: Context) {
        val ch = NotificationChannel(CHANNEL, "Scam alerts / धोखाधड़ी चेतावनी", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "Warnings about digital arrest and remote-access scams"
            enableVibration(true)
            vibrationPattern = longArrayOf(0, 400, 200, 400)
        }
        ctx.getSystemService(NotificationManager::class.java).createNotificationChannel(ch)
    }

    fun scamMessage(ctx: Context, app: String, sender: String, a: Assessment) {
        val w = WarningModel.fromAssessment(a, source = "$app · $sender")
        post(ctx, "⚠️ Scam message from $sender ($app)", a.adviceHi, w)
    }

    fun remoteControl(ctx: Context, appName: String, what: String) {
        val w = WarningModel(
            severity = "critical",
            titleHi = "कोई आपका फ़ोन देख या चला रहा है",
            titleEn = "Someone may be seeing or controlling your phone",
            messageHi = "कॉल के दौरान $what चालू है। अगर किसी ने इसे चालू करने को कहा है तो यह धोखाधड़ी है। तुरंत बंद करें और कॉल काटें।",
            messageEn = "$what is active during a call. If a caller asked you to start it, this is a scam. Stop it now and hang up.",
            reasons = listOf("$what active during a call"),
            coolingSeconds = 0,
        )
        post(ctx, "⚠️ $what active during a call", w.messageHi, w)
    }

    fun payment(ctx: Context, g: GuardResult) =
        post(ctx, "⚠️ Payment warning", g.messageHi, WarningModel.fromGuard(g))

    private fun post(ctx: Context, title: String, text: String, w: WarningModel) {
        val intent = Intent(ctx, WarningActivity::class.java).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            w.writeTo(this)
        }
        val id = nextId++
        val pi = PendingIntent.getActivity(ctx, id, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = Notification.Builder(ctx, CHANNEL)
            .setSmallIcon(android.R.drawable.stat_sys_warning)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(Notification.BigTextStyle().bigText(text))
            .setCategory(Notification.CATEGORY_ALARM)
            .setContentIntent(pi)
            .setAutoCancel(true)
            .build()
        try {
            ctx.getSystemService(NotificationManager::class.java).notify(id, n)
        } catch (_: SecurityException) { /* POST_NOTIFICATIONS not granted */ }
    }
}
