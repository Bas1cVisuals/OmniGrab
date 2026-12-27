package com.bas1cvisuals.omnigrab.core

import java.util.UUID

enum class TaskStatus(val label: String) {
    QUEUED("Queued"),
    FETCHING("Fetching"),
    DOWNLOADING("Downloading"),
    MERGING("Merging"),
    COMPLETED("Completed"),
    FAILED("Failed"),
    CANCELLED("Cancelled");

    val isActive: Boolean
        get() = this == QUEUED || this == FETCHING || this == DOWNLOADING || this == MERGING
}

data class FormatChoice(
    val formatId: String,
    val label: String,
    val ext: String,
    val height: Int = 0,
    val isAudioOnly: Boolean = false
)

data class MediaPreview(
    val url: String,
    val title: String,
    val extractor: String,
    val uploader: String = "",
    val durationSec: Long? = null,
    val viewCount: Long? = null,
    val thumbnailUrl: String = "",
    val isPlaylist: Boolean = false,
    val playlistCount: Int = 0,
    val isDirectFile: Boolean = false,
    val heights: List<Int> = emptyList(),
    val formats: List<FormatChoice> = emptyList()
)

data class DownloadTask(
    val taskId: String = UUID.randomUUID().toString().replace("-", "").take(10),
    val url: String,
    val presetId: String = "best_mp4",
    val presetLabel: String = "Best MP4",
    val customFormatId: String = "",
    val downloadPlaylist: Boolean = false,
    val embedSubtitles: Boolean = false,
    val embedThumbnail: Boolean = true,
    val embedMetadata: Boolean = true,
    val sponsorBlockRemove: Boolean = false,
    val trimStart: String = "",
    val trimEnd: String = "",
    val isAudio: Boolean = false,

    val title: String = "",
    val extractor: String = "",
    val thumbnailUrl: String = "",
    val status: TaskStatus = TaskStatus.QUEUED,
    val progress: Float = 0f,
    val speedText: String = "",
    val etaText: String = "",
    val sizeText: String = "",
    val errorMessage: String = "",
    val outputPath: String = "",
    val createdAt: Long = System.currentTimeMillis(),
    val completedAt: Long? = null
)

data class HistoryEntry(
    val taskId: String,
    val url: String,
    val title: String,
    val extractor: String,
    val thumbnailUrl: String,
    val presetId: String,
    val presetLabel: String,
    val outputPath: String,
    val sizeText: String,
    val isAudio: Boolean,
    val completedAt: Long
)

data class AppSettings(
    val defaultPresetId: String = "best_mp4",
    val maxParallelDownloads: Int = 2,
    val useAria2c: Boolean = true,
    val concurrentFragments: Int = 8,
    val embedThumbnail: Boolean = true,
    val embedMetadata: Boolean = true,
    val embedSubtitles: Boolean = false,
    val subtitleLang: String = "en.*",
    val sponsorBlockRemove: Boolean = false,
    val clipboardBanner: Boolean = true,
    val cookiesText: String = "",
    val extraArgs: String = "",
    val nightlyUpdates: Boolean = false
)

sealed class EngineState {
    data object Initializing : EngineState()
    data class Ready(val version: String) : EngineState()
    data class Error(val message: String) : EngineState()
}
