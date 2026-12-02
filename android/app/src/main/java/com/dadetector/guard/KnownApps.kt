package com.dadetector.guard

/** Package lists the guard reacts to. Kept small and explicit (no QUERY_ALL_PACKAGES). */
object KnownApps {

    /** Apps scammers use for "digital arrest" voice / video calls. */
    val CALL_APPS = setOf(
        "com.whatsapp", "com.whatsapp.w4b",
        "org.telegram.messenger", "org.telegram.messenger.web", "org.thunderdog.challegram",
        "com.skype.raider", "com.skype.m2",
        "org.thoughtcrime.securesms",                 // Signal
        "com.google.android.apps.tachyon",            // Google Meet (Duo)
        "us.zoom.videomeetings",
        "com.microsoft.teams",
        "jp.naver.line.android", "com.imo.android.imoim", "com.viber.voip",
    )

    /** Phone dialers (regular SIM calls). Any CATEGORY_CALL notification also counts. */
    val DIALER_APPS = setOf(
        "com.google.android.dialer", "com.android.dialer", "com.samsung.android.dialer",
        "com.android.incallui", "com.android.server.telecom", "com.oneplus.dialer",
        "com.miui.voip", "com.android.contacts", "com.coloros.phonemanager", "com.vivo.contacts",
        "com.truecaller",
    )

    /** UPI / banking / wallet apps: opening one during a suspicious call triggers the guard. */
    val PAYMENT_APPS = setOf(
        "com.phonepe.app", "com.google.android.apps.nbu.paisa.user", "net.one97.paytm",
        "in.org.npci.upiapp", "in.amazon.mShop.android.shopping", "com.dreamplug.androidapp",
        "com.mobikwik_new", "com.freecharge.android", "money.super.payments",
        "com.sbi.lotusintouch", "com.sbi.SBIFreedomPlus", "com.snapwork.hdfc", "com.hdfcbank.payzapp",
        "com.csam.icici.bank.imobile", "com.icicibank.imobile", "com.axis.mobile", "com.msf.kbank.mobile",
        "com.kotak811mobilebankingapp.instantsavingsupiscanandpayrecharge",
        "com.infrasofttech.indianbank", "com.bankofbaroda.mconnect", "com.baroda.barobank",
        "com.pnb.pnbone", "com.canarabank.mobility", "com.unionbankofindia.vyom",
        "com.idfcfirstbank.optimus", "com.yesbank", "com.fss.idbi",
        "com.bob.bobworld", "com.lcode.sbipos", "com.rblbank.mobank",
    )

    /** Remote-access / screen-share apps scammers ask victims to install. */
    val REMOTE_APPS = mapOf(
        "com.anydesk.anydeskandroid" to "AnyDesk",
        "com.teamviewer.quicksupport.market" to "TeamViewer",
        "com.teamviewer.teamviewer.market.mobile" to "TeamViewer",
        "com.carriez.flutter_hbb" to "RustDesk",
        "com.sand.airdroid" to "AirDroid",
        "com.sand.airdroidbiz" to "AirDroid",
        "com.splashtop.remote.pad.v2" to "Splashtop",
        "com.zoho.assist.agent" to "Zoho Assist",
    )

    /** Apps whose message notifications we scan for scam text. */
    val MESSAGE_APPS = CALL_APPS + setOf(
        "com.google.android.apps.messaging", "com.samsung.android.messaging", "com.android.mms",
        "com.truecaller",
    )
}
