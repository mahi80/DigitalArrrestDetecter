package com.dadetector.guard

import android.app.Application
import android.content.Context
import android.content.SharedPreferences
import uniffi.dad_core.Detector

class GuardApp : Application() {

    /** Compiled rules + regexes. Created lazily on first use, then shared by every session. */
    val detector: Detector by lazy { Detector() }

    val prefs: SharedPreferences by lazy { getSharedPreferences("guard", Context.MODE_PRIVATE) }

    var familyNumber: String
        get() = prefs.getString("family_number", "") ?: ""
        set(v) = prefs.edit().putString("family_number", v.trim()).apply()

    override fun onCreate() {
        super.onCreate()
        instance = this
        Alerts.createChannel(this)
    }

    companion object {
        lateinit var instance: GuardApp
            private set
    }
}
