package com.bas1cvisuals.omnigrab.ui.components

import android.content.Context
import android.content.Intent
import android.widget.Toast
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.FileProvider
import coil.compose.AsyncImage
import com.bas1cvisuals.omnigrab.core.*
import com.bas1cvisuals.omnigrab.ui.theme.OgColors
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

fun openFileSafely(context: Context, path: String) {
    if (path.isBlank()) return
    val file = File(path)
    if (!file.exists()) {
        Toast.makeText(context, "File not found on device.", Toast.LENGTH_SHORT).show()
        return
    }
    if (SecurityGuard.isDangerousExecutable(file.name)) {
        Toast.makeText(context, "Blocked auto-opening executable '${file.name}' for your safety.", Toast.LENGTH_LONG).show()
        return
    }
    runCatching {
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        val mime = context.contentResolver.getType(uri) ?: "*/*"
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, mime)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(intent)
    }.onFailure {
        Toast.makeText(context, "No app available to open this file.", Toast.LENGTH_SHORT).show()
    }
}

fun shareFileSafely(context: Context, path: String) {
    val file = File(path)
    if (!file.exists()) {
        Toast.makeText(context, "File not found.", Toast.LENGTH_SHORT).show()
        return
    }
    runCatching {
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = context.contentResolver.getType(uri) ?: "*/*"
            putExtra(Intent.EXTRA_STREAM, uri)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        context.startActivity(Intent.createChooser(intent, "Share downloaded media"))
    }.onFailure {
        Toast.makeText(context, "Could not share file.", Toast.LENGTH_SHORT).show()
    }
}

@Composable
fun GradientPrimaryButton(
    text: String,
    icon: ImageVector? = null,
    enabled: Boolean = true,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    val shape = RoundedCornerShape(11.dp)
    Box(
        modifier = modifier
            .height(46.dp)
            .clip(shape)
            .background(if (enabled) OgColors.PrimaryGradient else androidx.compose.ui.graphics.SolidColor(OgColors.BgElevated))
            .clickable(enabled = enabled, onClick = onClick)
            .padding(horizontal = 18.dp),
        contentAlignment = Alignment.Center
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (icon != null) {
                Icon(icon, contentDescription = null, tint = if (enabled) Color(0xFFF4F6FB) else OgColors.TextMuted, modifier = Modifier.size(18.dp))
            }
            Text(
                text = text,
                color = if (enabled) Color(0xFFF4F6FB) else OgColors.TextMuted,
                fontSize = 13.5.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1
            )
        }
    }
}

@Composable
fun OgChip(
    label: String,
    selected: Boolean,
    onClick: () -> Unit
) {
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(50),
        color = if (selected) OgColors.AccentSoft else Color(0xFF12151B),
        border = BorderStroke(1.dp, if (selected) OgColors.AccentBorder else OgColors.BorderDefault)
    ) {
        Text(
            text = label,
            color = if (selected) Color(0xFFE6EAF6) else OgColors.TextSecondary,
            fontSize = 12.sp,
            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
            maxLines = 1
        )
    }
}

@Composable
fun BadgeTag(text: String, accent: Boolean = false) {
    Surface(
        shape = RoundedCornerShape(6.dp),
        color = if (accent) OgColors.AccentSoft else OgColors.BgElevated,
        border = BorderStroke(1.dp, if (accent) OgColors.AccentBorder else OgColors.BorderDefault)
    ) {
        Text(
            text = text,
            color = if (accent) OgColors.AccentText else Color(0xFF98A2B3),
            fontSize = 10.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
        )
    }
}

@Composable
fun StatusPill(status: TaskStatus) {
    val (fg, bg) = when (status) {
        TaskStatus.QUEUED -> OgColors.TextSecondary to Color(0x1A98A2B3)
        TaskStatus.FETCHING -> Color(0xFF74B0DC) to Color(0x1F74B0DC)
        TaskStatus.DOWNLOADING -> OgColors.AccentText to OgColors.AccentSoft
        TaskStatus.MERGING -> OgColors.Warning to OgColors.WarningSoft
        TaskStatus.COMPLETED -> Color(0xFF52C290) to OgColors.SuccessSoft
        TaskStatus.FAILED -> Color(0xFFE18484) to OgColors.ErrorSoft
        TaskStatus.CANCELLED -> OgColors.TextMuted to Color(0x1A6C7689)
    }
    Surface(
        shape = RoundedCornerShape(50),
        color = bg,
        border = BorderStroke(1.dp, fg.copy(alpha = 0.28f))
    ) {
        Text(
            text = status.label,
            color = fg,
            fontSize = 10.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp)
        )
    }
}

@Composable
fun MediaThumbnail(url: String, fallback: String, modifier: Modifier = Modifier) {
    Box(
        modifier = modifier
            .clip(RoundedCornerShape(8.dp))
            .background(Color(0xFF1A1F28)),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = fallback.ifBlank { "MEDIA" }.take(8).uppercase(),
            color = OgColors.TextMuted,
            fontSize = 9.sp,
            fontWeight = FontWeight.Bold,
            letterSpacing = 0.6.sp
        )
        if (url.isNotBlank() && SecurityGuard.isValidUrl(url)) {
            AsyncImage(
                model = url,
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize()
            )
        }
    }
}

@Composable
fun MediaPreviewCard(
    preview: MediaPreview,
    selectedFormatId: String,
    onSelectFormat: (String) -> Unit,
    onDownload: () -> Unit,
    onDismiss: () -> Unit
) {
    Surface(
        shape = RoundedCornerShape(14.dp),
        color = OgColors.BgCard,
        border = BorderStroke(1.dp, OgColors.BorderHover)
    ) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.Top) {
                MediaThumbnail(
                    url = preview.thumbnailUrl,
                    fallback = preview.extractor,
                    modifier = Modifier.size(width = 112.dp, height = 66.dp)
                )
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = preview.title,
                        color = OgColors.TextPrimary,
                        fontSize = 13.5.sp,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                    val meta = buildList {
                        if (preview.extractor.isNotBlank()) add(preview.extractor)
                        if (preview.uploader.isNotBlank()) add(preview.uploader)
                        preview.durationSec?.let { add(SecurityGuard.formatDuration(it)) }
                        if (preview.isPlaylist) add("${preview.playlistCount} items")
                    }.joinToString(" · ")
                    Text(meta, color = OgColors.TextMuted, fontSize = 11.5.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                IconButton(onClick = onDismiss, modifier = Modifier.size(28.dp)) {
                    Icon(Icons.Outlined.Close, contentDescription = "Dismiss", tint = OgColors.TextMuted, modifier = Modifier.size(16.dp))
                }
            }
            if (preview.heights.isNotEmpty() || preview.isPlaylist || preview.isDirectFile) {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    if (preview.isPlaylist) BadgeTag("PLAYLIST · ${preview.playlistCount}", accent = true)
                    if (preview.isDirectFile) BadgeTag("DIRECT FILE", accent = true)
                    preview.heights.take(5).forEach { h ->
                        val lbl = when {
                            h >= 2160 -> "4K"
                            h >= 1440 -> "2K"
                            else -> "${h}p"
                        }
                        BadgeTag(lbl, accent = h >= 1080)
                    }
                }
            }
            if (preview.formats.isNotEmpty()) {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
                    OgChip(label = "Preset", selected = selectedFormatId.isEmpty(), onClick = { onSelectFormat("") })
                    preview.formats.take(2).forEach { f ->
                        val short = if (f.isAudioOnly) "Audio ${f.ext}" else "${f.height}p ${f.ext}"
                        OgChip(label = short, selected = selectedFormatId == f.formatId, onClick = { onSelectFormat(f.formatId) })
                    }
                }
            }
            GradientPrimaryButton(
                text = "Download Now",
                icon = Icons.Outlined.Download,
                modifier = Modifier.fillMaxWidth(),
                onClick = onDownload
            )
        }
    }
}

@Composable
fun DownloadTaskCard(
    task: DownloadTask,
    onCancel: () -> Unit,
    onRetry: () -> Unit,
    onOpen: () -> Unit,
    onShare: () -> Unit,
    onRemove: () -> Unit
) {
    val animProgress by animateFloatAsState(
        targetValue = (task.progress / 100f).coerceIn(0f, 1f),
        animationSpec = tween(durationMillis = 200),
        label = "dl_progress"
    )
    val barColor = when (task.status) {
        TaskStatus.COMPLETED -> OgColors.Success
        TaskStatus.FAILED -> OgColors.Error
        TaskStatus.MERGING -> OgColors.Warning
        else -> OgColors.AccentStart
    }

    Surface(
        shape = RoundedCornerShape(13.dp),
        color = OgColors.BgCard,
        border = BorderStroke(1.dp, OgColors.BorderSubtle),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(11.dp), verticalAlignment = Alignment.CenterVertically) {
                MediaThumbnail(
                    url = task.thumbnailUrl,
                    fallback = task.extractor.ifBlank { "MEDIA" },
                    modifier = Modifier.size(width = 86.dp, height = 50.dp)
                )
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(
                            text = task.title.ifBlank { SecurityGuard.redactUrl(task.url) },
                            color = OgColors.TextPrimary,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.SemiBold,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f)
                        )
                        StatusPill(task.status)
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                        if (task.extractor.isNotBlank()) BadgeTag(task.extractor.take(14))
                        BadgeTag(task.presetLabel, accent = true)
                        Spacer(Modifier.weight(1f))
                        val stats = buildList {
                            if (task.status == TaskStatus.DOWNLOADING) add("${task.progress.toInt()}%")
                            if (task.sizeText.isNotBlank()) add(task.sizeText)
                            if (task.speedText.isNotBlank()) add(task.speedText)
                            if (task.etaText.isNotBlank() && task.status == TaskStatus.DOWNLOADING) add("ETA ${task.etaText}")
                        }.joinToString(" · ")
                        if (stats.isNotBlank()) {
                            Text(stats, color = OgColors.TextMuted, fontSize = 10.5.sp, maxLines = 1)
                        }
                    }
                }
            }

            LinearProgressIndicator(
                progress = { animProgress },
                color = barColor,
                trackColor = OgColors.BgInset,
                modifier = Modifier.fillMaxWidth().height(5.dp).clip(RoundedCornerShape(3.dp))
            )

            if (task.status == TaskStatus.FAILED && task.errorMessage.isNotBlank()) {
                Text(task.errorMessage, color = Color(0xFFE18484), fontSize = 11.5.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }

            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
                Spacer(Modifier.weight(1f))
                if (task.status.isActive) {
                    TextButton(onClick = onCancel, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 2.dp)) {
                        Icon(Icons.Outlined.Stop, null, tint = Color(0xFFE49A9A), modifier = Modifier.size(14.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Stop", color = Color(0xFFE49A9A), fontSize = 12.sp)
                    }
                }
                if (task.status == TaskStatus.FAILED || task.status == TaskStatus.CANCELLED) {
                    TextButton(onClick = onRetry, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 2.dp)) {
                        Icon(Icons.Outlined.Refresh, null, tint = OgColors.AccentText, modifier = Modifier.size(14.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Retry", color = OgColors.AccentText, fontSize = 12.sp)
                    }
                }
                if (task.status == TaskStatus.COMPLETED) {
                    TextButton(onClick = onOpen, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 2.dp)) {
                        Icon(Icons.Outlined.PlayArrow, null, tint = OgColors.Success, modifier = Modifier.size(15.dp))
                        Spacer(Modifier.width(3.dp))
                        Text("Open", color = OgColors.Success, fontSize = 12.sp)
                    }
                    TextButton(onClick = onShare, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 2.dp)) {
                        Icon(Icons.Outlined.Share, null, tint = OgColors.TextSecondary, modifier = Modifier.size(14.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Share", color = OgColors.TextSecondary, fontSize = 12.sp)
                    }
                }
                if (!task.status.isActive) {
                    TextButton(onClick = onRemove, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 2.dp)) {
                        Icon(Icons.Outlined.Close, null, tint = OgColors.TextMuted, modifier = Modifier.size(14.dp))
                        Spacer(Modifier.width(3.dp))
                        Text("Remove", color = OgColors.TextMuted, fontSize = 12.sp)
                    }
                }
            }
        }
    }
}

@Composable
fun HistoryRowCard(
    entry: HistoryEntry,
    onOpen: () -> Unit,
    onShare: () -> Unit,
    onRedownload: () -> Unit,
    onDelete: () -> Unit
) {
    val dateTxt = if (entry.completedAt > 0) {
        SimpleDateFormat("MMM d, HH:mm", Locale.US).format(Date(entry.completedAt))
    } else ""

    Surface(
        shape = RoundedCornerShape(12.dp),
        color = OgColors.BgCard,
        border = BorderStroke(1.dp, OgColors.BorderSubtle),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
                MediaThumbnail(
                    url = entry.thumbnailUrl,
                    fallback = entry.extractor,
                    modifier = Modifier.size(width = 76.dp, height = 46.dp)
                )
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(
                        text = entry.title,
                        color = OgColors.TextPrimary,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                        BadgeTag(entry.extractor.take(14))
                        BadgeTag(entry.presetLabel, accent = true)
                        val info = listOf(entry.sizeText, dateTxt).filter { it.isNotBlank() }.joinToString(" · ")
                        if (info.isNotBlank()) Text(info, color = OgColors.TextMuted, fontSize = 10.5.sp)
                    }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp), modifier = Modifier.fillMaxWidth()) {
                Spacer(Modifier.weight(1f))
                TextButton(onClick = onOpen, contentPadding = PaddingValues(horizontal = 8.dp)) {
                    Text("Open", color = OgColors.Success, fontSize = 12.sp)
                }
                TextButton(onClick = onShare, contentPadding = PaddingValues(horizontal = 8.dp)) {
                    Text("Share", color = OgColors.TextSecondary, fontSize = 12.sp)
                }
                TextButton(onClick = onRedownload, contentPadding = PaddingValues(horizontal = 8.dp)) {
                    Text("Again", color = OgColors.AccentText, fontSize = 12.sp)
                }
                IconButton(onClick = onDelete, modifier = Modifier.size(32.dp)) {
                    Icon(Icons.Outlined.DeleteOutline, contentDescription = "Delete", tint = OgColors.TextMuted, modifier = Modifier.size(16.dp))
                }
            }
        }
    }
}

@Composable
fun EmptyStateCard(icon: ImageVector, title: String, subtitle: String) {
    Surface(
        shape = RoundedCornerShape(14.dp),
        color = OgColors.BgCard,
        border = BorderStroke(1.dp, OgColors.BorderSubtle),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(vertical = 36.dp, horizontal = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Icon(icon, contentDescription = null, tint = OgColors.TextMuted, modifier = Modifier.size(32.dp))
            Text(title, color = Color(0xFFC2CAD8), fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            Text(subtitle, color = OgColors.TextMuted, fontSize = 12.sp)
        }
    }
}
