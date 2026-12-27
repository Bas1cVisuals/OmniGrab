package com.bas1cvisuals.omnigrab.core

enum class PresetKind { VIDEO, AUDIO, BEST }

data class PresetSpec(
    val id: String,
    val label: String,
    val shortLabel: String,
    val kind: PresetKind,
    val height: Int? = null,
    val audioFormat: String? = null,
    val audioQuality: String? = null,
    val isAudioOnly: Boolean = kind == PresetKind.AUDIO
)

object Presets {
    val ALL: List<PresetSpec> = listOf(
        PresetSpec("best_mp4", "Best Video (MP4)", "Best MP4", PresetKind.VIDEO),
        PresetSpec("best_auto", "Best Quality (Original / MKV)", "Best Raw", PresetKind.BEST),
        PresetSpec("2160p", "4K Ultra HD (2160p)", "4K", PresetKind.VIDEO, height = 2160),
        PresetSpec("1440p", "2K Quad HD (1440p)", "1440p", PresetKind.VIDEO, height = 1440),
        PresetSpec("1080p", "Full HD (1080p)", "1080p", PresetKind.VIDEO, height = 1080),
        PresetSpec("720p", "HD (720p)", "720p", PresetKind.VIDEO, height = 720),
        PresetSpec("480p", "SD (480p)", "480p", PresetKind.VIDEO, height = 480),
        PresetSpec("mp3_320", "MP3 Audio (320 kbps)", "MP3 320k", PresetKind.AUDIO, audioFormat = "mp3", audioQuality = "320K"),
        PresetSpec("mp3_192", "MP3 Audio (192 kbps)", "MP3 192k", PresetKind.AUDIO, audioFormat = "mp3", audioQuality = "192K"),
        PresetSpec("m4a", "M4A Audio (AAC)", "M4A", PresetKind.AUDIO, audioFormat = "m4a", audioQuality = "0"),
        PresetSpec("flac", "FLAC Audio (Lossless)", "FLAC", PresetKind.AUDIO, audioFormat = "flac", audioQuality = "0"),
        PresetSpec("wav", "WAV Audio (Uncompressed)", "WAV", PresetKind.AUDIO, audioFormat = "wav", audioQuality = "0")
    )

    val QUICK_IDS = listOf("best_mp4", "2160p", "1080p", "720p", "480p", "mp3_320", "m4a", "flac")

    private val BY_ID = ALL.associateBy { it.id }

    fun byId(id: String?): PresetSpec = BY_ID[id] ?: ALL.first()
}
