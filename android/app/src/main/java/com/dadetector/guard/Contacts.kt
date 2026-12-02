package com.dadetector.guard

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.ContactsContract

object Contacts {

    private val PHONE_LIKE = Regex("^[+()\\d\\s-]{7,}$")

    fun looksLikeNumber(s: String) = PHONE_LIKE.matches(s.trim())

    /**
     * Is the caller a saved contact? Call notifications show the saved name for contacts and the
     * raw number otherwise (WhatsApp, dialers). Telegram shows profile names, so we also look the
     * name up. Without contacts permission every caller is treated as unknown (safer default).
     */
    fun isKnown(ctx: Context, caller: String): Boolean {
        val c = caller.trim().removePrefix("~").trim()
        if (c.isEmpty()) return false
        if (ctx.checkSelfPermission(Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
            return false
        }
        return try {
            if (looksLikeNumber(c)) {
                val uri = Uri.withAppendedPath(ContactsContract.PhoneLookup.CONTENT_FILTER_URI, Uri.encode(c))
                ctx.contentResolver.query(uri, arrayOf(ContactsContract.PhoneLookup._ID), null, null, null)
                    ?.use { it.count > 0 } ?: false
            } else {
                ctx.contentResolver.query(
                    ContactsContract.Contacts.CONTENT_URI,
                    arrayOf(ContactsContract.Contacts._ID),
                    "${ContactsContract.Contacts.DISPLAY_NAME_PRIMARY} = ?",
                    arrayOf(c), null,
                )?.use { it.count > 0 } ?: false
            }
        } catch (_: Exception) {
            false
        }
    }
}
