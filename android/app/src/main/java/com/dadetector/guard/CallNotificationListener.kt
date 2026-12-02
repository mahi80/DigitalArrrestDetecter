package com.dadetector.guard

import android.app.Notification
import android.os.Build
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import uniffi.dad_core.RiskLevel

/**
 * Builds the call picture from notifications only:
 *  - ongoing call notifications (WhatsApp/Telegram/Skype/phone) -> who, which app, video?, how long
 *  - remote-access session notifications (AnyDesk, TeamViewer...) and screen-share notices
 *  - message previews -> fed to the Rust detector, alert on scam text ("CBI notice", "digital arrest")
 */
class CallNotificationListener : NotificationListenerService() {

    private val lastText = object : LinkedHashMap<String, String>(64, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, String>?) = size > 64
    }

    override fun onListenerConnected() {
        try { activeNotifications?.forEach { handle(it) } } catch (_: Exception) {}
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        try { handle(sbn) } catch (_: Exception) { /* never crash the listener */ }
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification) {
        val pkg = sbn.packageName
        KnownApps.REMOTE_APPS[pkg]?.let { CallState.setRemote(it, false) }
        if (isScreenShareNotice(sbn)) CallState.setScreenShare(false)
        if (isCall(sbn)) CallState.endCall(sbn.key)
    }

    private fun handle(sbn: StatusBarNotification) {
        val pkg = sbn.packageName
        if (pkg == packageName) return
        val n = sbn.notification
        val title = n.extras.getCharSequence(Notification.EXTRA_TITLE)?.toString().orEmpty()
        val text = (n.extras.getCharSequence(Notification.EXTRA_BIG_TEXT)
            ?: n.extras.getCharSequence(Notification.EXTRA_TEXT))?.toString().orEmpty()

        // 1. Remote access / screen share
        KnownApps.REMOTE_APPS[pkg]?.let { name ->
            if (sbn.isOngoing) onRemoteStarted(name)
            return
        }
        if (isScreenShareNotice(sbn)) {
            CallState.setScreenShare(true)
            if (CallState.activeCall() != null) Alerts.remoteControl(this, getString(R.string.app_name), "Screen sharing")
            return
        }

        // 2. Calls
        if (isCall(sbn)) {
            val video = VIDEO.containsMatchIn("$title $text")
            if (CallState.activeCall()?.key == sbn.key) {
                if (video) CallState.markVideo()
                return // same call, just a timer update: skip the contacts lookup
            }
            val caller = callerName(n, title)
            CallState.startCall(
                CallState.ActiveCall(
                    key = sbn.key, pkg = pkg, caller = caller,
                    callerKnown = Contacts.isKnown(this, caller), isVideo = video,
                ),
            )
            return
        }

        // 3. Message previews
        if (pkg in KnownApps.MESSAGE_APPS && text.isNotBlank() && !sbn.isOngoing &&
            (n.flags and Notification.FLAG_GROUP_SUMMARY) == 0
        ) {
            val conv = "$pkg|$title"
            if (lastText[conv] == text) return
            lastText[conv] = text
            val a = CallState.feedText(conv, text)
            if (a.shouldAlert && (a.level == RiskLevel.HIGH || a.level == RiskLevel.CRITICAL)) {
                Alerts.scamMessage(this, CallState.appLabel(pkg), title, a)
            }
        }
    }

    private fun onRemoteStarted(name: String) {
        CallState.setRemote(name, true)
        if (CallState.activeCall() != null) Alerts.remoteControl(this, getString(R.string.app_name), name)
    }

    private fun isCall(sbn: StatusBarNotification): Boolean {
        val n = sbn.notification
        if (n.category == Notification.CATEGORY_CALL) return true
        if (Build.VERSION.SDK_INT >= 31 &&
            n.extras.getString(Notification.EXTRA_TEMPLATE) == "android.app.Notification\$CallStyle"
        ) return true
        val pkg = sbn.packageName
        if (!sbn.isOngoing || (pkg !in KnownApps.CALL_APPS && pkg !in KnownApps.DIALER_APPS)) return false
        val t = "${n.extras.getCharSequence(Notification.EXTRA_TITLE)} ${n.extras.getCharSequence(Notification.EXTRA_TEXT)}"
        return CALL_WORDS.containsMatchIn(t)
    }

    private fun isScreenShareNotice(sbn: StatusBarNotification): Boolean {
        if (sbn.packageName != "android" && sbn.packageName != "com.android.systemui") return false
        val n = sbn.notification
        val t = "${n.extras.getCharSequence(Notification.EXTRA_TITLE)} ${n.extras.getCharSequence(Notification.EXTRA_TEXT)}"
        return SCREEN_SHARE.containsMatchIn(t)
    }

    private fun callerName(n: Notification, title: String): String {
        val person: android.app.Person? = when {
            Build.VERSION.SDK_INT >= 33 ->
                n.extras.getParcelable(Notification.EXTRA_CALL_PERSON, android.app.Person::class.java)
            Build.VERSION.SDK_INT >= 31 ->
                @Suppress("DEPRECATION") n.extras.getParcelable(Notification.EXTRA_CALL_PERSON)
            else -> null
        }
        person?.name?.toString()?.takeIf { it.isNotBlank() }?.let { return it }
        return title
    }

    companion object {
        private val CALL_WORDS = Regex("(?i)call|calling|ongoing|कॉल|वीडियो|ringing")
        private val VIDEO = Regex("(?i)video|वीडियो")
        private val SCREEN_SHARE = Regex("(?i)shar(ing|e) (your |the )?screen|screen (is being )?shar|casting|recording or casting|स्क्रीन शेयर")
    }
}
