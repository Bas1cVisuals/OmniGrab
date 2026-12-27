package com.bas1cvisuals.omnigrab.core

import java.io.File
import java.net.InetAddress
import java.net.URI

/**
 * Centralized security validation, sanitization, and secret redaction for OmniGrab Android.
 */
object SecurityGuard {
    const val MAX_URL_LENGTH = 4096
    const val MAX_BATCH_URLS = 200
    const val MAX_CLIPBOARD_SCAN = 4096

    private val URL_REGEX = Regex("""https?://[^\s<>"'`]+""", RegexOption.IGNORE_CASE)
    private val CONTROL_REGEX = Regex("""[\x00-\x1f\x7f]""")
    private val ANSI_REGEX = Regex("""\u001B\[[0-9;]*[A-Za-z]""")
    private val FORMAT_ID_REGEX = Regex("""^[A-Za-z0-9._+\-]{1,64}$""")
    private val TIMESTAMP_REGEX = Regex("""^\d{1,3}(?::[0-5]\d){0,2}(?:\.\d{1,3})?$""")
    private val SUB_LANG_REGEX = Regex("""^[A-Za-z0-9.*,_\-]{1,64}$""")

    private val RESERVED_NAMES = setOf(
        "CON", "PRN", "AUX", "NUL",
        "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
        "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
    )

    private val DANGEROUS_EXTS = setOf(
        ".apk", ".apks", ".xapk", ".exe", ".bat", ".cmd", ".sh", ".ps1",
        ".vbs", ".js", ".jar", ".dex", ".so", ".msi", ".scr", ".hta"
    )

    private val SENSITIVE_KEYS = setOf(
        "token", "access_token", "auth", "auth_token", "api_key", "apikey", "key",
        "sig", "signature", "x-amz-signature", "x-amz-security-token", "x-amz-credential",
        "password", "passwd", "pwd", "secret", "session", "sessionid", "sid",
        "cookie", "bearer", "jwt", "expires"
    )

    private val BLOCKED_FLAGS = setOf(
        "--exec", "--exec-before-download", "--config-location", "--config-locations",
        "--plugin-dirs", "--netrc-cmd", "--batch-file", "-a", "--load-info-json",
        "--print-to-file", "--paths", "-P", "--output", "-o", "--cookies",
        "--cookies-from-browser", "--download-archive", "--write-pages", "--dump-pages"
    )

    val DIRECT_MEDIA_EXTS = setOf(
        ".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".ts",
        ".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".opus",
        ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".avif",
        ".zip", ".rar", ".7z", ".pdf"
    )

    fun stripAnsi(text: String?): String = ANSI_REGEX.replace(text.orEmpty(), "")

    fun isValidUrl(raw: String?): Boolean {
        if (raw.isNullOrBlank()) return false
        val u = raw.trim()
        if (u.length > MAX_URL_LENGTH || u.startsWith("-")) return false
        if (CONTROL_REGEX.containsMatchIn(u) || u.any { it.isWhitespace() }) return false
        return try {
            val uri = URI(u)
            val scheme = uri.scheme?.lowercase()
            (scheme == "http" || scheme == "https") && !uri.host.isNullOrBlank()
        } catch (_: Exception) {
            false
        }
    }

    fun extractUrls(text: String?, maxCount: Int = MAX_BATCH_URLS): List<String> {
        if (text.isNullOrBlank()) return emptyList()
        val sample = text.take(150_000)
        val seen = LinkedHashSet<String>()
        for (match in URL_REGEX.findAll(sample)) {
            val cleaned = match.value.trimEnd('.', ',', ';', ':', '!', ')', ']', '}', '>', '"', '\'')
            if (cleaned.isNotEmpty() && isValidUrl(cleaned)) {
                seen.add(cleaned)
                if (seen.size >= maxCount) break
            }
        }
        return seen.toList()
    }

    fun isLikelyDirectFile(url: String): Boolean {
        if (!isValidUrl(url)) return false
        return try {
            val path = (URI(url).path ?: "").lowercase()
            DIRECT_MEDIA_EXTS.any { path.endsWith(it) }
        } catch (_: Exception) {
            false
        }
    }

    fun isSafeRedirectTarget(url: String, blockPrivate: Boolean = false): Boolean {
        if (!isValidUrl(url)) return false
        return try {
            val host = (URI(url).host ?: return false).lowercase()
            if (host == "169.254.169.254" || host == "metadata.google.internal") return false
            if (blockPrivate) {
                if (host == "localhost" || host.endsWith(".local")) return false
                val addr = InetAddress.getByName(host)
                if (addr.isLoopbackAddress || addr.isLinkLocalAddress || addr.isSiteLocalAddress || addr.isAnyLocalAddress) {
                    return false
                }
            }
            true
        } catch (_: Exception) {
            false
        }
    }

    fun sanitizeFilename(name: String?, fallback: String = "download"): String {
        val base = name.orEmpty().replace('\\', '/').substringAfterLast('/')
        var cleaned = base.replace(Regex("""[<>:"/\\|?*\x00-\x1f\x7f]"""), "_")
            .replace("..", "_")
            .trim(' ', '.')
        if (cleaned.isBlank()) cleaned = fallback

        val dotIdx = cleaned.lastIndexOf('.')
        var stem = if (dotIdx > 0) cleaned.substring(0, dotIdx) else cleaned
        val ext = if (dotIdx > 0) cleaned.substring(dotIdx).take(16) else ""
        if (stem.uppercase() in RESERVED_NAMES) stem = "_$stem"
        val maxStem = (150 - ext.length).coerceAtLeast(1)
        stem = stem.take(maxStem).trimEnd(' ', '.').ifBlank { fallback }
        return "$stem$ext"
    }

    fun isWithinDirectory(baseDir: File, target: File): Boolean = try {
        val basePath = baseDir.canonicalPath
        val targetPath = target.canonicalPath
        targetPath == basePath || targetPath.startsWith(basePath + File.separator)
    } catch (_: Exception) {
        false
    }

    fun isDangerousExecutable(path: String): Boolean {
        val lower = path.lowercase()
        return DANGEROUS_EXTS.any { lower.endsWith(it) }
    }

    fun isValidFormatId(fid: String): Boolean = FORMAT_ID_REGEX.matches(fid.trim())

    fun isValidTimestamp(ts: String): Boolean {
        val s = ts.trim()
        return s.isEmpty() || TIMESTAMP_REGEX.matches(s)
    }

    fun sanitizeSubLang(lang: String): String {
        val s = lang.trim()
        return if (SUB_LANG_REGEX.matches(s)) s else "en.*"
    }

    fun filterExtraArgs(raw: String): Pair<List<String>, List<String>> {
        if (raw.isBlank()) return emptyList<String>() to emptyList()
        val tokens = raw.trim().split(Regex("""\s+"""))
        val safe = mutableListOf<String>()
        val blocked = mutableListOf<String>()
        var skipNext = false
        for (tok in tokens) {
            if (skipNext) {
                skipNext = false
                continue
            }
            val cleaned = tok.trim('"', '\'')
            if (cleaned.isBlank() || CONTROL_REGEX.containsMatchIn(cleaned)) continue
            val flag = cleaned.substringBefore('=').lowercase()
            if (flag in BLOCKED_FLAGS || cleaned == "--") {
                blocked.add(flag)
                if (!cleaned.contains('=') && cleaned != "--") skipNext = true
                continue
            }
            safe.add(cleaned)
        }
        return safe to blocked
    }

    fun redactUrl(raw: String): String = try {
        val uri = URI(raw)
        val rawQuery = uri.rawQuery
        val safeQuery = if (rawQuery.isNullOrBlank()) {
            null
        } else {
            rawQuery.split('&').joinToString("&") { pair ->
                val idx = pair.indexOf('=')
                if (idx <= 0) pair
                else {
                    val k = pair.substring(0, idx)
                    if (k.lowercase() in SENSITIVE_KEYS) "$k=***" else pair
                }
            }
        }
        val safeAuth = if (uri.rawUserInfo != null) "***" else null
        URI(uri.scheme, safeAuth, uri.host, uri.port, uri.path, safeQuery, null).toString()
    } catch (_: Exception) {
        "<url>"
    }

    fun formatBytes(bytes: Long?): String {
        if (bytes == null || bytes <= 0L) return "—"
        var v = bytes.toDouble()
        val units = arrayOf("B", "KB", "MB", "GB", "TB")
        for (u in units) {
            if (v < 1024.0 || u == "TB") {
                return if (u == "B") "${v.toLong()} B" else String.format("%.1f %s", v, u)
            }
            v /= 1024.0
        }
        return "—"
    }

    fun formatDuration(seconds: Long?): String {
        if (seconds == null || seconds < 0) return "—"
        val h = seconds / 3600
        val m = (seconds % 3600) / 60
        val s = seconds % 60
        return if (h > 0) String.format("%d:%02d:%02d", h, m, s) else String.format("%d:%02d", m, s)
    }

    fun formatEta(seconds: Long?): String {
        if (seconds == null || seconds < 0) return "--:--"
        val h = seconds / 3600
        val m = (seconds % 3600) / 60
        val s = seconds % 60
        return when {
            h > 0 -> "${h}h ${m}m"
            m > 0 -> "${m}m ${s}s"
            else -> "${s}s"
        }
    }
}
