package com.bas1cvisuals.omnigrab

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build
import com.bas1cvisuals.omnigrab.core.DownloadEngine

class OmniGrabApp : Application() {
    override fun onCreate() {
        super.onCreate()
        createNotificationChannels()
        DownloadEngine.init(this)
    }

    private fun createNotificationChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = getSystemService(NotificationManager::class.java)
            val channel = NotificationChannel(
                CHANNEL_DOWNLOADS,
                "Active Downloads",
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = "Shows progress for active OmniGrab downloads"
                setShowBadge(false)
            }
            nm?.createNotificationChannel(channel)
        }
    }

    companion object {
        const val CHANNEL_DOWNLOADS = "omnigrab_downloads"
    }
}
