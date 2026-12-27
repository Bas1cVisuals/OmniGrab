package com.bas1cvisuals.omnigrab.core

import android.content.Context
import android.media.MediaScannerConnection
import android.os.Environment
import com.yausername.aria2c.Aria2c
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.URI
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit

/**
 * Core OmniGrab Android Engine:
 * - Embedded Python + yt-dlp + FFmpeg + aria2c (via youtubedl-android 0.18.1)
 * - True parallel queue (1..4 concurrent downloads)
 * - Hardened SecurityGuard checks + secret log redaction
 * - Atomic .part OkHttp fallback for direct HTTP media/image/file URLs
 */
object DownloadEngine {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private lateinit var appContext: Context
    private lateinit var store: PreferencesStore
    @Volatile
    private var initialized = false

    private val httpClient = OkHttpClient.Builder()
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .followRedirects(false)
        .followSslRedirects(false)
        .build()

    private val runningJobs = ConcurrentHashMap<String, Job>()
    private val runningProcessIds = ConcurrentHashMap<String, String>()

    private val _engineState = MutableStateFlow<EngineState>(EngineState.Initializing)
    val engineState: StateFlow<EngineState> = _engineState.asStateFlow()

    private val _settings = MutableStateFlow(AppSettings())
    val settings: StateFlow<AppSettings> = _settings.asStateFlow()

    private val _tasks = MutableStateFlow<List<DownloadTask>>(emptyList())
    val tasks: StateFlow<List<DownloadTask>> = _tasks.asStateFlow()

    private val _history = MutableStateFlow<List<HistoryEntry>>(emptyList())
    val history: StateFlow<List<HistoryEntry>> = _history.asStateFlow()

    private val _logs = MutableStateFlow<List<String>>(emptyList())
    val logs: StateFlow<List<String>> = _logs.asStateFlow()

    private val _updatingEngine = MutableStateFlow(false)
    val updatingEngine: StateFlow<Boolean> = _updatingEngine.asStateFlow()

    private val timeFmt = SimpleDateFormat("HH:mm:ss", Locale.US)

    fun init(context: Context) {
        if (initialized) return
        initialized = true
        appContext = context.applicationContext
        store = PreferencesStore(appContext)
        _settings.value = store.loadSettings()
        _history.value = store.loadHistory()
        log("OmniGrab Android v2.0.0 starting — SecurityGuard active.")

        scope.launch {
            try {
                YoutubeDL.getInstance().init(appContext)
                runCatching { FFmpeg.getInstance().init(appContext) }
                    .onFailure { log("[Warn] FFmpeg init: ${it.message}") }
                runCatching { Aria2c.getInstance().init(appContext) }
                    .onFailure { log("[Warn] aria2c init: ${it.message}") }
                val ver = runCatching { YoutubeDL.getInstance().version(appContext) }.getOrNull() ?: "Ready"
                _engineState.value = EngineState.Ready(ver)
                log("Local engine ready — yt-dlp $ver")
            } catch (e: Exception) {
                _engineState.value = EngineState.Error(e.message ?: "Engine init failed")
                log("[Error] Engine init failed: ${e.message}")
            }
        }
    }

    fun log(msg: String) {
        val line = "[${timeFmt.format(Date())}] ${SecurityGuard.stripAnsi(msg)}"
        _logs.update { (it + line).takeLast(400) }
    }

    fun clearLogs() {
        _logs.value = emptyList()
    }

    fun updateSettings(newSettings: AppSettings) {
        val (safeExtra, blocked) = SecurityGuard.filterExtraArgs(newSettings.extraArgs)
        if (blocked.isNotEmpty()) {
            log("[Security] Blocked disallowed extra flags: ${blocked.joinToString(", ")}")
        }
        val clean = newSettings.copy(
            maxParallelDownloads = newSettings.maxParallelDownloads.coerceIn(1, 4),
            concurrentFragments = newSettings.concurrentFragments.coerceIn(1, 16),
            subtitleLang = SecurityGuard.sanitizeSubLang(newSettings.subtitleLang),
            extraArgs = safeExtra.joinToString(" ")
        )
        _settings.value = clean
        if (::store.isInitialized) store.saveSettings(clean)
        dispatchQueue()
    }

    fun getOutputDir(): File {
        val base = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)
        val dir = File(base, "OmniGrab")
        if (!dir.exists()) dir.mkdirs()
        return if (dir.canWrite()) dir else File(appContext.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS), "OmniGrab").apply { mkdirs() }
    }

    private fun getCookiesFile(): File? {
        val text = _settings.value.cookiesText.trim()
        if (text.isBlank()) return null
        return try {
            File(appContext.filesDir, "cookies.txt").apply { writeText(text) }
        } catch (_: Exception) {
            null
        }
    }

    suspend fun updateEngine(nightly: Boolean): Result<String> = withContext(Dispatchers.IO) {
        _updatingEngine.value = true
        try {
            val channel = if (nightly) YoutubeDL.UpdateChannel.NIGHTLY else YoutubeDL.UpdateChannel.STABLE
            val channelLabel = if (nightly) "NIGHTLY" else "STABLE"
            log("Updating yt-dlp ($channelLabel)...")
            val status = YoutubeDL.getInstance().updateYoutubeDL(appContext, channel)
            val ver = runCatching { YoutubeDL.getInstance().version(appContext) }.getOrNull() ?: "Ready"
            _engineState.value = EngineState.Ready(ver)
            val msg = when (status) {
                YoutubeDL.UpdateStatus.DONE -> "Updated yt-dlp to $ver"
                else -> "yt-dlp is already up to date ($ver)"
            }
            log(msg)
            Result.success(msg)
        } catch (e: Exception) {
            val err = e.message ?: "Update failed"
            log("[Update Error] $err")
            Result.failure(e)
        } finally {
            _updatingEngine.value = false
        }
    }

    suspend fun analyzeUrl(rawUrl: String): Result<MediaPreview> = withContext(Dispatchers.IO) {
        val url = rawUrl.trim()
        if (!SecurityGuard.isValidUrl(url)) {
            return@withContext Result.failure(IllegalArgumentException("Enter a valid http:// or https:// URL."))
        }
        try {
            val request = YoutubeDLRequest(url).apply {
                addOption("--dump-single-json")
                addOption("--no-download")
                addOption("--flat-playlist")
                addOption("--no-color")
                addOption("--no-warnings")
                getCookiesFile()?.let { addOption("--cookies", it.absolutePath) }
            }
            log("Analyzing ${SecurityGuard.redactUrl(url)}")
            val res = YoutubeDL.getInstance().execute(request)
            val rawLine = SecurityGuard.stripAnsi(res.out).trim().lines().lastOrNull { it.startsWith("{") }
                ?: throw IllegalStateException("No metadata returned")
            val json = JSONObject(rawLine)
            val isPlaylist = json.optString("_type") == "playlist"
            val entries = json.optJSONArray("entries")
            val heights = sortedSetOf<Int>(reverseOrder())
            val formats = mutableListOf<FormatChoice>()
            val fArr = json.optJSONArray("formats")
            if (fArr != null) {
                for (i in 0 until fArr.length()) {
                    val f = fArr.optJSONObject(i) ?: continue
                    val fid = f.optString("format_id", "").trim()
                    if (!SecurityGuard.isValidFormatId(fid)) continue
                    val vcodec = f.optString("vcodec", "none")
                    val acodec = f.optString("acodec", "none")
                    val hasV = vcodec != "none" && vcodec.isNotBlank()
                    val hasA = acodec != "none" && acodec.isNotBlank()
                    if (!hasV && !hasA) continue
                    val h = f.optInt("height", 0)
                    if (hasV && h > 0) heights.add(h)
                    val ext = f.optString("ext", "").uppercase()
                    val size = f.optLong("filesize", f.optLong("filesize_approx", 0L)).takeIf { it > 0 }
                    val sizeTxt = if (size != null) " · ~${SecurityGuard.formatBytes(size)}" else ""
                    val label = if (hasV) {
                        val kind = if (hasA) "Video+Audio" else "Video"
                        "${if (h > 0) "${h}p" else "Video"} · $kind · $ext$sizeTxt"
                    } else {
                        val abr = f.optDouble("abr", 0.0).toInt()
                        "Audio ${if (abr > 0) "${abr}k" else ""} · $ext$sizeTxt"
                    }
                    formats.add(FormatChoice(fid, label, ext, h, !hasV))
                }
            }
            val thumb = json.optString("thumbnail", "").let { if (SecurityGuard.isValidUrl(it)) it else "" }
            val preview = MediaPreview(
                url = url,
                title = json.optString("title", json.optString("id", SecurityGuard.redactUrl(url))).take(240),
                extractor = json.optString("extractor_key", json.optString("extractor", URI(url).host ?: "Web")).take(40),
                uploader = json.optString("uploader", json.optString("channel", "")).take(80),
                durationSec = json.optLong("duration", -1L).takeIf { it >= 0 },
                viewCount = json.optLong("view_count", -1L).takeIf { it >= 0 },
                thumbnailUrl = thumb,
                isPlaylist = isPlaylist,
                playlistCount = json.optInt("playlist_count", entries?.length() ?: 0),
                heights = heights.take(6),
                formats = formats.sortedWith(compareByDescending<FormatChoice> { !it.isAudioOnly }.thenByDescending { it.height }).take(30)
            )
            Result.success(preview)
        } catch (e: Exception) {
            if (SecurityGuard.isLikelyDirectFile(url)) {
                val probe = probeDirectUrl(url)
                if (probe != null) return@withContext Result.success(probe)
            }
            val err = SecurityGuard.stripAnsi(e.message).lines().lastOrNull().orEmpty().ifBlank { "Could not analyze link" }
            log("[Analyze Error] $err")
            Result.failure(IllegalStateException(err))
        }
    }

    private fun probeDirectUrl(url: String): MediaPreview? = try {
        val resp = executeSafeHttp("HEAD", url)
        resp.use {
            if (!it.isSuccessful) return null
            val name = filenameFromHeaders(url, it.header("Content-Disposition"), it.header("Content-Type"))
            val len = it.header("Content-Length")?.toLongOrNull()
            val ext = name.substringAfterLast('.', "FILE").uppercase()
            val isImg = ext in setOf("JPG", "JPEG", "PNG", "WEBP", "GIF")
            MediaPreview(
                url = url,
                title = name,
                extractor = URI(url).host ?: "Direct",
                thumbnailUrl = if (isImg) url else "",
                isDirectFile = true,
                formats = listOf(
                    FormatChoice("direct", "Direct File · $ext${if (len != null) " · ${SecurityGuard.formatBytes(len)}" else ""}", ext)
                )
            )
        }
    } catch (_: Exception) {
        null
    }

    fun enqueue(
        rawUrl: String,
        presetId: String = _settings.value.defaultPresetId,
        customFormatId: String = "",
        preview: MediaPreview? = null,
        downloadPlaylist: Boolean = false,
        embedSubtitles: Boolean = _settings.value.embedSubtitles,
        sponsorBlock: Boolean = _settings.value.sponsorBlockRemove,
        trimStart: String = "",
        trimEnd: String = ""
    ): DownloadTask? {
        val url = rawUrl.trim()
        if (!SecurityGuard.isValidUrl(url)) {
            log("[Security] Rejected invalid URL: ${SecurityGuard.redactUrl(url)}")
            return null
        }
        val preset = Presets.byId(presetId)
        val safeFmt = if (customFormatId == "direct" || SecurityGuard.isValidFormatId(customFormatId)) customFormatId else ""
        val pLabel = when {
            safeFmt == "direct" -> "Direct"
            safeFmt.isNotEmpty() -> "Fmt $safeFmt"
            else -> preset.shortLabel
        }
        val task = DownloadTask(
            url = url,
            presetId = preset.id,
            presetLabel = pLabel,
            customFormatId = safeFmt,
            downloadPlaylist = downloadPlaylist,
            embedSubtitles = embedSubtitles,
            embedThumbnail = _settings.value.embedThumbnail,
            embedMetadata = _settings.value.embedMetadata,
            sponsorBlockRemove = sponsorBlock,
            trimStart = if (SecurityGuard.isValidTimestamp(trimStart)) trimStart.trim() else "",
            trimEnd = if (SecurityGuard.isValidTimestamp(trimEnd)) trimEnd.trim() else "",
            isAudio = preset.isAudioOnly,
            title = preview?.title.orEmpty(),
            extractor = preview?.extractor.orEmpty(),
            thumbnailUrl = preview?.thumbnailUrl?.takeIf { SecurityGuard.isValidUrl(it) }.orEmpty()
        )
        _tasks.update { listOf(task) + it }
        dispatchQueue()
        return task
    }

    fun enqueueBatch(urls: List<String>, presetId: String, playlist: Boolean = false) {
        val valid = urls.filter { SecurityGuard.isValidUrl(it) }.take(SecurityGuard.MAX_BATCH_URLS)
        val preset = Presets.byId(presetId)
        val newTasks = valid.map { u ->
            DownloadTask(
                url = u.trim(),
                presetId = preset.id,
                presetLabel = preset.shortLabel,
                downloadPlaylist = playlist,
                embedSubtitles = _settings.value.embedSubtitles,
                embedThumbnail = _settings.value.embedThumbnail,
                embedMetadata = _settings.value.embedMetadata,
                sponsorBlockRemove = _settings.value.sponsorBlockRemove,
                isAudio = preset.isAudioOnly
            )
        }
        if (newTasks.isNotEmpty()) {
            _tasks.update { newTasks.reversed() + it }
            log("Queued ${newTasks.size} batch URLs (${preset.shortLabel}).")
            dispatchQueue()
        }
    }

    fun cancelTask(taskId: String) {
        runningProcessIds.remove(taskId)?.let { pid ->
            runCatching { YoutubeDL.getInstance().destroyProcessById(pid) }
        }
        runningJobs.remove(taskId)?.cancel()
        mutateTask(taskId) {
            if (it.status.isActive) it.copy(status = TaskStatus.CANCELLED, speedText = "", etaText = "") else it
        }
        dispatchQueue()
    }

    fun cancelAll() {
        val activeIds = _tasks.value.filter { it.status.isActive }.map { it.taskId }
        activeIds.forEach { cancelTask(it) }
    }

    fun retryTask(taskId: String) {
        mutateTask(taskId) {
            it.copy(status = TaskStatus.QUEUED, progress = 0f, errorMessage = "", speedText = "", etaText = "")
        }
        dispatchQueue()
    }

    fun retryAllFailed() {
        _tasks.update { list ->
            list.map {
                if (it.status == TaskStatus.FAILED || it.status == TaskStatus.CANCELLED) {
                    it.copy(status = TaskStatus.QUEUED, progress = 0f, errorMessage = "", speedText = "", etaText = "")
                } else it
            }
        }
        dispatchQueue()
    }

    fun removeTask(taskId: String) {
        if (runningJobs.containsKey(taskId)) return
        _tasks.update { it.filterNot { t -> t.taskId == taskId } }
    }

    fun clearCompleted() {
        _tasks.update { it.filterNot { t -> t.status == TaskStatus.COMPLETED } }
    }

    fun deleteHistoryItem(taskId: String) {
        _history.update { list -> list.filterNot { it.taskId == taskId } }
        if (::store.isInitialized) store.saveHistory(_history.value)
    }

    fun clearHistory() {
        _history.value = emptyList()
        if (::store.isInitialized) store.saveHistory(emptyList())
    }

    private fun mutateTask(taskId: String, transform: (DownloadTask) -> DownloadTask) {
        _tasks.update { list ->
            list.map { if (it.taskId == taskId) transform(it) else it }
        }
    }

    private fun dispatchQueue() {
        val maxParallel = _settings.value.maxParallelDownloads.coerceIn(1, 4)
        while (runningJobs.size < maxParallel) {
            val next = _tasks.value.lastOrNull { it.status == TaskStatus.QUEUED && !runningJobs.containsKey(it.taskId) }
                ?: break
            startTask(next)
        }
    }

    private fun startTask(task: DownloadTask) {
        mutateTask(task.taskId) { it.copy(status = TaskStatus.FETCHING, errorMessage = "") }
        val job = scope.launch {
            try {
                if (task.customFormatId == "direct") {
                    runDirectDownload(task)
                } else {
                    runYtdlpDownload(task)
                }
            } catch (e: kotlinx.coroutines.CancellationException) {
                mutateTask(task.taskId) { it.copy(status = TaskStatus.CANCELLED, speedText = "", etaText = "") }
            } catch (e: Exception) {
                val err = SecurityGuard.stripAnsi(e.message).lines().lastOrNull().orEmpty().ifBlank { "Download failed" }
                log("[Error] $err")
                mutateTask(task.taskId) { it.copy(status = TaskStatus.FAILED, errorMessage = err.take(260), speedText = "", etaText = "") }
            } finally {
                runningJobs.remove(task.taskId)
                runningProcessIds.remove(task.taskId)
                dispatchQueue()
            }
        }
        runningJobs[task.taskId] = job
    }

    private fun runYtdlpDownload(task: DownloadTask) {
        val s = _settings.value
        val outDir = getOutputDir()
        val preset = Presets.byId(task.presetId)
        val request = YoutubeDLRequest(task.url).apply {
            addOption("--newline")
            addOption("--no-color")
            addOption("--no-warnings")
            addOption("-o", File(outDir, "%(title).120B [%(id)s].%(ext)s").absolutePath)
            addOption("-N", s.concurrentFragments.coerceIn(1, 16).toString())

            when {
                task.customFormatId.isNotEmpty() -> {
                    addOption("-f", "${task.customFormatId}+bestaudio/${task.customFormatId}/best")
                    addOption("--merge-output-format", "mp4")
                }
                preset.kind == PresetKind.AUDIO -> {
                    addOption("-f", "bestaudio/best")
                    addOption("-x")
                    addOption("--audio-format", preset.audioFormat ?: "mp3")
                    addOption("--audio-quality", preset.audioQuality ?: "0")
                }
                preset.kind == PresetKind.BEST -> {
                    addOption("-f", "bv*+ba/b")
                    addOption("--merge-output-format", "mkv")
                }
                preset.height != null -> {
                    val h = preset.height
                    addOption("-f", "bv*[height<=$h][ext=mp4]+ba[ext=m4a]/bv*[height<=$h]+ba/b[height<=$h]/best")
                    addOption("--merge-output-format", "mp4")
                }
                else -> {
                    addOption("-f", "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b[ext=mp4]/best")
                    addOption("--merge-output-format", "mp4")
                }
            }

            if (s.useAria2c && preset.kind != PresetKind.AUDIO && task.trimStart.isBlank() && task.trimEnd.isBlank()) {
                addOption("--downloader", "libaria2c.so")
                addOption("--downloader-args", "aria2c:-x 8 -k 2M")
            }
            addOption(if (task.downloadPlaylist) "--yes-playlist" else "--no-playlist")
            if (task.embedMetadata) addOption("--embed-metadata")
            if (task.embedThumbnail && preset.audioFormat != "wav") addOption("--embed-thumbnail")
            if (task.embedSubtitles) {
                addOption("--write-subs")
                addOption("--write-auto-subs")
                addOption("--sub-langs", SecurityGuard.sanitizeSubLang(s.subtitleLang))
                addOption("--embed-subs")
            }
            if (task.sponsorBlockRemove) addOption("--sponsorblock-remove", "default")
            if (task.trimStart.isNotBlank() || task.trimEnd.isNotBlank()) {
                val start = task.trimStart.ifBlank { "0:00" }
                val end = task.trimEnd.ifBlank { "inf" }
                addOption("--download-sections", "*$start-$end")
            }
            addOption("--print", "before_dl:OG_META|%(title)s|%(extractor_key)s|%(thumbnail)s")
            addOption("--print", "after_move:OG_FILE|%(filepath)s")
            addOption("--no-simulate")
            getCookiesFile()?.let { addOption("--cookies", it.absolutePath) }

            val (safeExtra, blocked) = SecurityGuard.filterExtraArgs(s.extraArgs)
            if (blocked.isNotEmpty()) log("[Security] Ignored blocked flags: ${blocked.joinToString(", ")}")
            safeExtra.forEach { addOption(it) }
        }

        val procId = "og_${task.taskId}"
        runningProcessIds[task.taskId] = procId
        log("Starting ${preset.shortLabel}: ${SecurityGuard.redactUrl(task.url)}")

        var finalFile = ""
        var unsupported = false

        try {
            YoutubeDL.getInstance().execute(request, procId) { progress, etaSec, rawLine ->
                val line = SecurityGuard.stripAnsi(rawLine).trim()
                if (line.startsWith("OG_META|")) {
                    val p = line.split("|", limit = 4)
                    mutateTask(task.taskId) {
                        it.copy(
                            title = p.getOrNull(1)?.takeIf { v -> v != "NA" && v.isNotBlank() }?.take(240) ?: it.title,
                            extractor = p.getOrNull(2)?.takeIf { v -> v != "NA" && v.isNotBlank() }?.take(40) ?: it.extractor,
                            thumbnailUrl = p.getOrNull(3)?.takeIf { v -> v != "NA" && SecurityGuard.isValidUrl(v) } ?: it.thumbnailUrl
                        )
                    }
                } else if (line.startsWith("OG_FILE|")) {
                    val fp = line.substringAfter("OG_FILE|").trim()
                    if (fp.isNotBlank() && fp != "NA") {
                        val candidate = File(fp)
                        if (SecurityGuard.isWithinDirectory(outDir, candidate)) {
                            finalFile = candidate.absolutePath
                        }
                    }
                } else {
                    if (line.contains("Unsupported URL", ignoreCase = true)) unsupported = true
                    if (line.contains("[Merger]") || line.contains("[ExtractAudio]") || line.contains("[EmbedThumbnail]")) {
                        mutateTask(task.taskId) { it.copy(status = TaskStatus.MERGING, speedText = "", etaText = "") }
                    }
                }

                if (progress >= 0f) {
                    val pct = progress.coerceIn(0f, 100f)
                    val speedMatch = Regex("""at\s+([\d.]+[KMG]i?B/s)""").find(line)?.groupValues?.getOrNull(1).orEmpty()
                    val sizeMatch = Regex("""of\s+~?([\d.]+[KMG]i?B)""").find(line)?.groupValues?.getOrNull(1).orEmpty()
                    mutateTask(task.taskId) {
                        it.copy(
                            status = if (pct >= 100f && it.status != TaskStatus.COMPLETED) TaskStatus.MERGING else TaskStatus.DOWNLOADING,
                            progress = pct,
                            etaText = if (etaSec >= 0) SecurityGuard.formatEta(etaSec) else it.etaText,
                            speedText = speedMatch.ifBlank { it.speedText },
                            sizeText = sizeMatch.ifBlank { it.sizeText }
                        )
                    }
                }
            }

            if (finalFile.isNotBlank()) scanMediaFile(File(finalFile))
            val fSize = finalFile.takeIf { it.isNotBlank() }?.let { File(it) }?.takeIf { it.isFile }?.length()
            completeTask(task.taskId, finalFile, SecurityGuard.formatBytes(fSize))
        } catch (e: Exception) {
            if (unsupported || SecurityGuard.isLikelyDirectFile(task.url)) {
                log("Retrying with direct HTTP download fallback...")
                runDirectDownload(task)
            } else {
                throw e
            }
        }
    }

    private fun runDirectDownload(task: DownloadTask) {
        val outDir = getOutputDir()
        val resp = executeSafeHttp("GET", task.url)
        var partFile: File? = null
        try {
            if (!resp.isSuccessful) throw IllegalStateException("HTTP ${resp.code}")
            val body = resp.body ?: throw IllegalStateException("Empty response body")
            val fname = filenameFromHeaders(task.url, resp.header("Content-Disposition"), resp.header("Content-Type"))
            var dest = File(outDir, fname)
            if (dest.exists()) {
                val stem = dest.nameWithoutExtension
                val ext = dest.extension.let { if (it.isNotEmpty()) ".$it" else "" }
                var idx = 1
                while (File(outDir, "$stem ($idx)$ext").exists()) idx++
                dest = File(outDir, "$stem ($idx)$ext")
            }
            if (!SecurityGuard.isWithinDirectory(outDir, dest)) {
                throw SecurityException("Unsafe output path blocked.")
            }
            partFile = File(outDir, ".${dest.name}.${task.taskId}.part")
            val total = body.contentLength()
            mutateTask(task.taskId) {
                it.copy(
                    title = dest.name,
                    extractor = URI(task.url).host ?: "Direct",
                    status = TaskStatus.DOWNLOADING
                )
            }

            val start = System.currentTimeMillis()
            var downloaded = 0L
            var lastEmit = 0L
            body.byteStream().use { input ->
                FileOutputStream(partFile).use { out ->
                    val buf = ByteArray(65536)
                    while (true) {
                        val read = input.read(buf)
                        if (read == -1) break
                        out.write(buf, 0, read)
                        downloaded += read
                        val now = System.currentTimeMillis()
                        if (now - lastEmit >= 120) {
                            lastEmit = now
                            val elapsedSec = ((now - start) / 1000.0).coerceAtLeast(0.05)
                            val speed = (downloaded / elapsedSec).toLong()
                            val pct = if (total > 0) (downloaded * 100f / total).coerceIn(0f, 100f) else 0f
                            val eta = if (total > 0 && speed > 0) (total - downloaded) / speed else -1L
                            mutateTask(task.taskId) {
                                it.copy(
                                    progress = pct,
                                    speedText = "${SecurityGuard.formatBytes(speed)}/s",
                                    etaText = if (eta >= 0) SecurityGuard.formatEta(eta) else "--:--",
                                    sizeText = if (total > 0) "${SecurityGuard.formatBytes(downloaded)} / ${SecurityGuard.formatBytes(total)}" else SecurityGuard.formatBytes(downloaded)
                                )
                            }
                        }
                    }
                }
            }
            if (!partFile.renameTo(dest)) {
                partFile.copyTo(dest, overwrite = true)
                partFile.delete()
            }
            partFile = null
            scanMediaFile(dest)
            completeTask(task.taskId, dest.absolutePath, SecurityGuard.formatBytes(downloaded))
        } catch (e: Exception) {
            partFile?.delete()
            throw e
        } finally {
            resp.close()
        }
    }

    private fun completeTask(taskId: String, outputPath: String, sizeText: String) {
        val now = System.currentTimeMillis()
        var doneTask: DownloadTask? = null
        mutateTask(taskId) {
            val updated = it.copy(
                status = TaskStatus.COMPLETED,
                progress = 100f,
                speedText = "",
                etaText = "",
                outputPath = outputPath,
                sizeText = sizeText.ifBlank { it.sizeText },
                completedAt = now
            )
            doneTask = updated
            updated
        }
        doneTask?.let { t ->
            log("[Done] ${t.title.ifBlank { SecurityGuard.redactUrl(t.url) }}")
            val entry = HistoryEntry(
                taskId = t.taskId,
                url = t.url,
                title = t.title.ifBlank { SecurityGuard.redactUrl(t.url) },
                extractor = t.extractor.ifBlank { "Web" },
                thumbnailUrl = t.thumbnailUrl,
                presetId = t.presetId,
                presetLabel = t.presetLabel,
                outputPath = t.outputPath,
                sizeText = t.sizeText,
                isAudio = t.isAudio,
                completedAt = now
            )
            _history.update { (listOf(entry) + it.filterNot { e -> e.taskId == entry.taskId }).take(500) }
            if (::store.isInitialized) store.saveHistory(_history.value)
        }
    }

    private fun executeSafeHttp(method: String, startUrl: String): okhttp3.Response {
        var current = startUrl
        repeat(9) {
            if (!SecurityGuard.isSafeRedirectTarget(current)) {
                throw SecurityException("Blocked unsafe redirect target.")
            }
            val req = Request.Builder()
                .url(current)
                .method(method, null)
                .header("User-Agent", "Mozilla/5.0 (Linux; Android 14) OmniGrab/2.0")
                .build()
            val resp = httpClient.newCall(req).execute()
            if (resp.code in listOf(301, 302, 303, 307, 308)) {
                val loc = resp.header("Location")
                resp.close()
                if (loc.isNullOrBlank()) throw IllegalStateException("Missing redirect Location.")
                current = URI(current).resolve(loc).toString()
            } else {
                return resp
            }
        }
        throw IllegalStateException("Too many redirects.")
    }

    private fun filenameFromHeaders(url: String, cd: String?, ctype: String?): String {
        if (!cd.isNullOrBlank()) {
            Regex("""filename\*=UTF-8''([^;\r\n]+)""", RegexOption.IGNORE_CASE).find(cd)?.groupValues?.getOrNull(1)?.let {
                return SecurityGuard.sanitizeFilename(java.net.URLDecoder.decode(it, "UTF-8"))
            }
            Regex("""filename="?([^";\r\n]+)"?""", RegexOption.IGNORE_CASE).find(cd)?.groupValues?.getOrNull(1)?.let {
                return SecurityGuard.sanitizeFilename(it)
            }
        }
        val pathName = (try { URI(url).path } catch (_: Exception) { "" })?.substringAfterLast('/').orEmpty()
        if (pathName.contains('.')) return SecurityGuard.sanitizeFilename(pathName)
        val ext = when {
            ctype?.contains("mp4") == true -> ".mp4"
            ctype?.contains("mpeg") == true -> ".mp3"
            ctype?.contains("png") == true -> ".png"
            ctype?.contains("jpeg") == true -> ".jpg"
            ctype?.contains("webp") == true -> ".webp"
            ctype?.contains("pdf") == true -> ".pdf"
            else -> ".bin"
        }
        return SecurityGuard.sanitizeFilename((pathName.ifBlank { "download" }) + ext)
    }

    private fun scanMediaFile(file: File) {
        if (!file.exists()) return
        MediaScannerConnection.scanFile(appContext, arrayOf(file.absolutePath), null, null)
    }
}
