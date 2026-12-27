package com.bas1cvisuals.omnigrab.ui.screens

import android.content.ClipboardManager
import android.content.Context
import android.widget.Toast
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.bas1cvisuals.omnigrab.core.*
import com.bas1cvisuals.omnigrab.service.DownloadService
import com.bas1cvisuals.omnigrab.ui.components.*
import com.bas1cvisuals.omnigrab.ui.theme.OgColors
import kotlinx.coroutines.launch

@Composable
fun DownloadScreen(
    onOpenQueue: () -> Unit,
    onOpenBatch: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val engineState by DownloadEngine.engineState.collectAsState()
    val settings by DownloadEngine.settings.collectAsState()
    val tasks by DownloadEngine.tasks.collectAsState()

    var urlText by remember { mutableStateOf("") }
    var selectedPreset by remember(settings.defaultPresetId) { mutableStateOf(settings.defaultPresetId) }
    var customFormatId by remember { mutableStateOf("") }
    var playlist by remember { mutableStateOf(false) }
    var subtitles by remember(settings.embedSubtitles) { mutableStateOf(settings.embedSubtitles) }
    var sponsorBlock by remember(settings.sponsorBlockRemove) { mutableStateOf(settings.sponsorBlockRemove) }
    var showTrim by remember { mutableStateOf(false) }
    var trimStart by remember { mutableStateOf("") }
    var trimEnd by remember { mutableStateOf("") }
    var analyzing by remember { mutableStateOf(false) }
    var preview by remember { mutableStateOf<MediaPreview?>(null) }

    // Safe clipboard link auto-detect
    var clipboardUrl by remember { mutableStateOf("") }
    LaunchedEffect(settings.clipboardBanner) {
        if (!settings.clipboardBanner) return@LaunchedEffect
        val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
        val raw = cm?.primaryClip?.getItemAt(0)?.text?.toString().orEmpty()
        if (raw.length <= SecurityGuard.MAX_CLIPBOARD_SCAN) {
            val found = SecurityGuard.extractUrls(raw, maxCount = 1).firstOrNull()
            if (found != null && found != urlText) clipboardUrl = found
        }
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        // Header
        item {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text("OmniGrab", color = OgColors.TextPrimary, fontSize = 23.sp, fontWeight = FontWeight.Bold)
                    val statusTxt = when (val st = engineState) {
                        EngineState.Initializing -> "Initializing local engine..."
                        is EngineState.Ready -> "yt-dlp ${st.version} · Protected locally"
                        is EngineState.Error -> "Engine error — check Settings"
                    }
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                        Icon(
                            Icons.Outlined.Shield,
                            contentDescription = null,
                            tint = if (engineState is EngineState.Ready) OgColors.Success else OgColors.Warning,
                            modifier = Modifier.size(13.dp)
                        )
                        Text(statusTxt, color = OgColors.TextMuted, fontSize = 11.5.sp)
                    }
                }
                FilledTonalIconButton(
                    onClick = onOpenBatch,
                    colors = IconButtonDefaults.filledTonalIconButtonColors(containerColor = OgColors.BgElevated)
                ) {
                    Icon(Icons.Outlined.PlaylistAdd, contentDescription = "Batch Add", tint = OgColors.TextPrimary)
                }
            }
        }

        // Clipboard Banner (redacted URL)
        if (clipboardUrl.isNotBlank()) {
            item {
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = OgColors.AccentSoft,
                    border = BorderStroke(1.dp, OgColors.AccentBorder),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Icon(Icons.Outlined.Link, null, tint = OgColors.AccentText, modifier = Modifier.size(16.dp))
                        Text(
                            text = SecurityGuard.redactUrl(clipboardUrl),
                            color = Color(0xFFC2C9EA),
                            fontSize = 11.5.sp,
                            maxLines = 1,
                            modifier = Modifier.weight(1f)
                        )
                        TextButton(onClick = {
                            urlText = clipboardUrl
                            clipboardUrl = ""
                        }, contentPadding = PaddingValues(horizontal = 8.dp)) {
                            Text("Use", color = Color(0xFFE6EAF6), fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                        }
                        IconButton(onClick = { clipboardUrl = "" }, modifier = Modifier.size(24.dp)) {
                            Icon(Icons.Outlined.Close, null, tint = OgColors.TextSecondary, modifier = Modifier.size(14.dp))
                        }
                    }
                }
            }
        }

        // Hero Input Card
        item {
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = OgColors.BgCard,
                border = BorderStroke(1.dp, OgColors.BorderDefault),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    OutlinedTextField(
                        value = urlText,
                        onValueChange = { urlText = it },
                        placeholder = { Text("Paste video, reel, playlist or file link...", color = OgColors.TextMuted, fontSize = 13.5.sp) },
                        singleLine = true,
                        shape = RoundedCornerShape(11.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedBorderColor = OgColors.AccentStart,
                            unfocusedBorderColor = OgColors.BorderDefault,
                            focusedContainerColor = OgColors.BgInset,
                            unfocusedContainerColor = OgColors.BgInset,
                            focusedTextColor = OgColors.TextPrimary,
                            unfocusedTextColor = OgColors.TextPrimary
                        ),
                        trailingIcon = {
                            if (urlText.isNotEmpty()) {
                                IconButton(onClick = { urlText = ""; preview = null }) {
                                    Icon(Icons.Outlined.Close, null, tint = OgColors.TextMuted, modifier = Modifier.size(18.dp))
                                }
                            } else {
                                IconButton(onClick = {
                                    val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                                    val txt = cm?.primaryClip?.getItemAt(0)?.text?.toString().orEmpty()
                                    if (txt.isNotBlank()) urlText = txt.take(SecurityGuard.MAX_URL_LENGTH)
                                }) {
                                    Icon(Icons.Outlined.ContentPaste, null, tint = OgColors.TextSecondary, modifier = Modifier.size(18.dp))
                                }
                            }
                        },
                        modifier = Modifier.fillMaxWidth()
                    )

                    // Quality preset chips
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(7.dp)
                    ) {
                        Presets.QUICK_IDS.forEach { pid ->
                            val spec = Presets.byId(pid)
                            OgChip(
                                label = spec.shortLabel,
                                selected = selectedPreset == pid,
                                onClick = { selectedPreset = pid; customFormatId = "" }
                            )
                        }
                    }

                    // Compact toggles
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(7.dp)
                    ) {
                        OgChip("Playlist", playlist) { playlist = !playlist }
                        OgChip("Subtitles", subtitles) { subtitles = !subtitles }
                        OgChip("Skip Sponsors", sponsorBlock) { sponsorBlock = !sponsorBlock }
                        OgChip("Clip Trim", showTrim) { showTrim = !showTrim }
                    }

                    if (showTrim) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(
                                value = trimStart,
                                onValueChange = { trimStart = it },
                                label = { Text("Start (00:00)", fontSize = 11.sp) },
                                singleLine = true,
                                modifier = Modifier.weight(1f),
                                colors = OutlinedTextFieldDefaults.colors(
                                    focusedBorderColor = OgColors.AccentStart,
                                    unfocusedBorderColor = OgColors.BorderDefault,
                                    focusedTextColor = OgColors.TextPrimary,
                                    unfocusedTextColor = OgColors.TextPrimary
                                )
                            )
                            OutlinedTextField(
                                value = trimEnd,
                                onValueChange = { trimEnd = it },
                                label = { Text("End (01:30)", fontSize = 11.sp) },
                                singleLine = true,
                                modifier = Modifier.weight(1f),
                                colors = OutlinedTextFieldDefaults.colors(
                                    focusedBorderColor = OgColors.AccentStart,
                                    unfocusedBorderColor = OgColors.BorderDefault,
                                    focusedTextColor = OgColors.TextPrimary,
                                    unfocusedTextColor = OgColors.TextPrimary
                                )
                            )
                        }
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(9.dp), modifier = Modifier.fillMaxWidth()) {
                        OutlinedButton(
                            onClick = {
                                val first = SecurityGuard.extractUrls(urlText, 1).firstOrNull()
                                if (first == null) {
                                    Toast.makeText(context, "Paste a valid http/https link first", Toast.LENGTH_SHORT).show()
                                    return@OutlinedButton
                                }
                                urlText = first
                                analyzing = true
                                scope.launch {
                                    val r = DownloadEngine.analyzeUrl(first)
                                    analyzing = false
                                    r.onSuccess {
                                        preview = it
                                        if (it.isPlaylist) playlist = true
                                    }.onFailure {
                                        Toast.makeText(context, it.message ?: "Analyze failed", Toast.LENGTH_SHORT).show()
                                    }
                                }
                            },
                            enabled = !analyzing,
                            shape = RoundedCornerShape(11.dp),
                            border = BorderStroke(1.dp, OgColors.BorderDefault),
                            modifier = Modifier.height(46.dp).weight(1f)
                        ) {
                            if (analyzing) {
                                CircularProgressIndicator(modifier = Modifier.size(16.dp), strokeWidth = 2.dp, color = OgColors.AccentText)
                            } else {
                                Icon(Icons.Outlined.Search, null, tint = OgColors.TextSecondary, modifier = Modifier.size(17.dp))
                            }
                            Spacer(Modifier.width(6.dp))
                            Text(if (analyzing) "Analyzing" else "Analyze", color = OgColors.TextPrimary, fontSize = 13.sp)
                        }

                        GradientPrimaryButton(
                            text = "Download",
                            icon = Icons.Outlined.Download,
                            modifier = Modifier.weight(1.35f),
                            onClick = {
                                val urls = SecurityGuard.extractUrls(urlText)
                                if (urls.isEmpty()) {
                                    Toast.makeText(context, "Enter a valid http/https URL", Toast.LENGTH_SHORT).show()
                                    return@GradientPrimaryButton
                                }
                                if (!SecurityGuard.isValidTimestamp(trimStart) || !SecurityGuard.isValidTimestamp(trimEnd)) {
                                    Toast.makeText(context, "Invalid trim time (use MM:SS)", Toast.LENGTH_SHORT).show()
                                    return@GradientPrimaryButton
                                }
                                if (urls.size > 1) {
                                    DownloadEngine.enqueueBatch(urls, selectedPreset, playlist)
                                } else {
                                    val activePrev = preview?.takeIf { it.url == urls.first() }
                                    DownloadEngine.enqueue(
                                        rawUrl = urls.first(),
                                        presetId = selectedPreset,
                                        customFormatId = if (activePrev?.isDirectFile == true) "direct" else customFormatId,
                                        preview = activePrev,
                                        downloadPlaylist = playlist,
                                        embedSubtitles = subtitles,
                                        sponsorBlock = sponsorBlock,
                                        trimStart = trimStart,
                                        trimEnd = trimEnd
                                    )
                                }
                                DownloadService.ensureRunning(context)
                                urlText = ""
                                preview = null
                                customFormatId = ""
                                Toast.makeText(context, "Added to queue", Toast.LENGTH_SHORT).show()
                            }
                        )
                    }
                }
            }
        }

        // Preview Card
        preview?.let { p ->
            item {
                MediaPreviewCard(
                    preview = p,
                    selectedFormatId = customFormatId,
                    onSelectFormat = { customFormatId = it },
                    onDownload = {
                        DownloadEngine.enqueue(
                            rawUrl = p.url,
                            presetId = selectedPreset,
                            customFormatId = if (p.isDirectFile) "direct" else customFormatId,
                            preview = p,
                            downloadPlaylist = playlist,
                            embedSubtitles = subtitles,
                            sponsorBlock = sponsorBlock,
                            trimStart = trimStart,
                            trimEnd = trimEnd
                        )
                        DownloadService.ensureRunning(context)
                        preview = null
                        urlText = ""
                        Toast.makeText(context, "Download started", Toast.LENGTH_SHORT).show()
                    },
                    onDismiss = { preview = null }
                )
            }
        }

        // Recent & Active Section Header
        item {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("RECENT & ACTIVE", color = OgColors.TextMuted, fontSize = 11.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.9.sp)
                TextButton(onClick = onOpenQueue, contentPadding = PaddingValues(horizontal = 6.dp)) {
                    Text("Full Queue", color = OgColors.TextSecondary, fontSize = 12.sp)
                    Icon(Icons.Outlined.ChevronRight, null, tint = OgColors.TextSecondary, modifier = Modifier.size(16.dp))
                }
            }
        }

        if (tasks.isEmpty()) {
            item {
                EmptyStateCard(
                    icon = Icons.Outlined.Download,
                    title = "Ready for your first link",
                    subtitle = "Paste a URL above or share directly from YouTube, Instagram, X, or Chrome."
                )
            }
        } else {
            items(tasks.take(6), key = { it.taskId }) { t ->
                DownloadTaskCard(
                    task = t,
                    onCancel = { DownloadEngine.cancelTask(t.taskId) },
                    onRetry = { DownloadEngine.retryTask(t.taskId); DownloadService.ensureRunning(context) },
                    onOpen = { openFileSafely(context, t.outputPath) },
                    onShare = { shareFileSafely(context, t.outputPath) },
                    onRemove = { DownloadEngine.removeTask(t.taskId) }
                )
            }
        }
    }
}
