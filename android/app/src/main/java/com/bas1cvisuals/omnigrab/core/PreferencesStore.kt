package com.bas1cvisuals.omnigrab.core

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/**
 * 100% offline local persistence for settings and download history.
 */
class PreferencesStore(context: Context) {
    private val prefs = context.getSharedPreferences("omnigrab_prefs", Context.MODE_PRIVATE)

    fun loadSettings(): AppSettings {
        val raw = prefs.getString("settings_json", null) ?: return AppSettings()
        return try {
            val o = JSONObject(raw)
            val preset = o.optString("defaultPresetId", "best_mp4").let {
                if (Presets.ALL.any { p -> p.id == it }) it else "best_mp4"
            }
            AppSettings(
                defaultPresetId = preset,
                maxParallelDownloads = o.optInt("maxParallelDownloads", 2).coerceIn(1, 4),
                useAria2c = o.optBoolean("useAria2c", true),
                concurrentFragments = o.optInt("concurrentFragments", 8).coerceIn(1, 16),
                embedThumbnail = o.optBoolean("embedThumbnail", true),
                embedMetadata = o.optBoolean("embedMetadata", true),
                embedSubtitles = o.optBoolean("embedSubtitles", false),
                subtitleLang = SecurityGuard.sanitizeSubLang(o.optString("subtitleLang", "en.*")),
                sponsorBlockRemove = o.optBoolean("sponsorBlockRemove", false),
                clipboardBanner = o.optBoolean("clipboardBanner", true),
                cookiesText = o.optString("cookiesText", "").take(200_000),
                extraArgs = o.optString("extraArgs", "").take(512),
                nightlyUpdates = o.optBoolean("nightlyUpdates", false)
            )
        } catch (_: Exception) {
            AppSettings()
        }
    }

    fun saveSettings(s: AppSettings) {
        val safe = s.copy(
            maxParallelDownloads = s.maxParallelDownloads.coerceIn(1, 4),
            concurrentFragments = s.concurrentFragments.coerceIn(1, 16),
            subtitleLang = SecurityGuard.sanitizeSubLang(s.subtitleLang),
            extraArgs = SecurityGuard.filterExtraArgs(s.extraArgs).first.joinToString(" ")
        )
        val o = JSONObject().apply {
            put("defaultPresetId", safe.defaultPresetId)
            put("maxParallelDownloads", safe.maxParallelDownloads)
            put("useAria2c", safe.useAria2c)
            put("concurrentFragments", safe.concurrentFragments)
            put("embedThumbnail", safe.embedThumbnail)
            put("embedMetadata", safe.embedMetadata)
            put("embedSubtitles", safe.embedSubtitles)
            put("subtitleLang", safe.subtitleLang)
            put("sponsorBlockRemove", safe.sponsorBlockRemove)
            put("clipboardBanner", safe.clipboardBanner)
            put("cookiesText", safe.cookiesText)
            put("extraArgs", safe.extraArgs)
            put("nightlyUpdates", safe.nightlyUpdates)
        }
        prefs.edit().putString("settings_json", o.toString()).apply()
    }

    fun loadHistory(): List<HistoryEntry> {
        val raw = prefs.getString("history_json", null) ?: return emptyList()
        return try {
            val arr = JSONArray(raw)
            val list = ArrayList<HistoryEntry>(arr.length())
            for (i in 0 until arr.length().coerceAtMost(500)) {
                val o = arr.optJSONObject(i) ?: continue
                val url = o.optString("url", "")
                if (!SecurityGuard.isValidUrl(url)) continue
                val thumb = o.optString("thumbnailUrl", "").let { if (SecurityGuard.isValidUrl(it)) it else "" }
                list.add(
                    HistoryEntry(
                        taskId = o.optString("taskId", ""),
                        url = url,
                        title = o.optString("title", url).take(300),
                        extractor = o.optString("extractor", "").take(64),
                        thumbnailUrl = thumb,
                        presetId = o.optString("presetId", "best_mp4"),
                        presetLabel = o.optString("presetLabel", "Best MP4"),
                        outputPath = o.optString("outputPath", ""),
                        sizeText = o.optString("sizeText", ""),
                        isAudio = o.optBoolean("isAudio", false),
                        completedAt = o.optLong("completedAt", 0L)
                    )
                )
            }
            list
        } catch (_: Exception) {
            emptyList()
        }
    }

    fun saveHistory(items: List<HistoryEntry>) {
        val arr = JSONArray()
        for (h in items.take(500)) {
            arr.put(JSONObject().apply {
                put("taskId", h.taskId)
                put("url", h.url)
                put("title", h.title)
                put("extractor", h.extractor)
                put("thumbnailUrl", h.thumbnailUrl)
                put("presetId", h.presetId)
                put("presetLabel", h.presetLabel)
                put("outputPath", h.outputPath)
                put("sizeText", h.sizeText)
                put("isAudio", h.isAudio)
                put("completedAt", h.completedAt)
            })
        }
        prefs.edit().putString("history_json", arr.toString()).apply()
    }
}
