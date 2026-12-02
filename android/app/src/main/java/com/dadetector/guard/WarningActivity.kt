package com.dadetector.guard

import android.app.Activity
import android.content.Intent
import android.os.Bundle

/** Opened from an alert notification, or from the in-app tests. */
class WarningActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        show(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        show(intent)
    }

    private fun show(i: Intent) {
        setContentView(
            WarningView.build(
                this, WarningModel.readFrom(i),
                onGoBack = {
                    startActivity(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                    finish()
                },
                onContinue = { finish() },
            ),
        )
    }
}
