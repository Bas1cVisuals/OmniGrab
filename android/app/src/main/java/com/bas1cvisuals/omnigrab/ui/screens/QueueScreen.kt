package com.bas1cvisuals.omnigrab.ui.screens

import android.widget.Toast
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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

@Composable
fun QueueScreen(showBatchDialog: Boolean, onDismissBatch: () -> Unit, onOpenBatch: () -> Unit) {
    val context = LocalContext.current
    val tasks by DownloadEngine.tasks.collectAsState()
    val settings by DownloadEngine.settings.collectAsState()
    var filter by remember { mutableStateOf("All") }

    val filtered = remember(tasks, filter) {
        when (filter) {
            "Active" -> tasks.filter { it.status.isActive }
            "Done" -> tasks.filter { it.status == TaskStatus.COMPLETED }
            "Failed" -> tasks.filter { it.status == TaskStatus.FAILED || it.status == TaskStatus.CANCELLED }
            else -> tasks
        }
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("Queue", color = OgColors.TextPrimary, fontSize = 23.sp, fontWeight = FontWeight.Bold)
                    Text("${tasks.count { it.status.isActive }} active · ${settings.maxParallelDownloads} parallel max", color = OgColors.TextMuted, fontSize = 11.5.sp)
                }
                GradientPrimaryButton(text = "Batch", icon = Icons.Outlined.Add, onClick = onOpenBatch)
            }
        }

        item {
            Row(horizontalArrangement = Arrangement.spacedBy(7.dp), modifier = Modifier.fillMaxWidth()) {
                listOf("All", "Active", "Done", "Failed").forEach { name ->
                    OgChip(label = name, selected = filter == name, onClick = { filter = name })
                }
            }
        }

        if (tasks.isNotEmpty()) {
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    TextButton(onClick = { DownloadEngine.retryAllFailed(); DownloadService.ensureRunning(context) }) {
                        Text("Retry Failed", color = OgColors.AccentText, fontSize = 12.sp)
                    }
                    TextButton(onClick = { DownloadEngine.cancelAll() }) {
                        Text("Stop All", color = Color(0xFFE49A9A), fontSize = 12.sp)
                    }
                    TextButton(onClick = { DownloadEngine.clearCompleted() }) {
                        Text("Clear Done", color = OgColors.TextSecondary, fontSize = 12.sp)
                    }
                }
            }
        }

        if (filtered.isEmpty()) {
            item {
                EmptyStateCard(
                    icon = Icons.Outlined.Layers,
                    title = "No downloads in '$filter'",
                    subtitle = "Tap Batch above to queue up to 200 links at once."
                )
            }
        } else {
            items(filtered, key = { it.taskId }) { t ->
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

    if (showBatchDialog) {
        var rawText by remember { mutableStateOf("") }
        var batchPreset by remember { mutableStateOf(settings.defaultPresetId) }
        var isPlaylist by remember { mutableStateOf(false) }
        val detected = remember(rawText) { SecurityGuard.extractUrls(rawText) }

        AlertDialog(
            onDismissRequest = onDismissBatch,
            containerColor = OgColors.BgCard,
            title = { Text("Batch Add URLs", color = OgColors.TextPrimary, fontWeight = FontWeight.Bold) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("${detected.size} valid link${if (detected.size == 1) "" else "s"} detected", color = OgColors.AccentText, fontSize = 12.sp)
                    OutlinedTextField(
                        value = rawText,
                        onValueChange = { rawText = it },
                        placeholder = { Text("Paste multiple links or mixed text...", color = OgColors.TextMuted, fontSize = 12.5.sp) },
                        modifier = Modifier.fillMaxWidth().height(150.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedBorderColor = OgColors.AccentStart,
                            unfocusedBorderColor = OgColors.BorderDefault,
                            focusedContainerColor = OgColors.BgInset,
                            unfocusedContainerColor = OgColors.BgInset,
                            focusedTextColor = OgColors.TextPrimary,
                            unfocusedTextColor = OgColors.TextPrimary
                        )
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("best_mp4", "1080p", "720p", "mp3_320").forEach { pid ->
                            OgChip(Presets.byId(pid).shortLabel, batchPreset == pid) { batchPreset = pid }
                        }
                    }
                    OgChip("Include Playlists", isPlaylist) { isPlaylist = !isPlaylist }
                }
            },
            confirmButton = {
                Button(
                    onClick = {
                        if (detected.isEmpty()) {
                            Toast.makeText(context, "No valid URLs found", Toast.LENGTH_SHORT).show()
                        } else {
                            DownloadEngine.enqueueBatch(detected, batchPreset, isPlaylist)
                            DownloadService.ensureRunning(context)
                            onDismissBatch()
                        }
                    },
                    shape = RoundedCornerShape(9.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = OgColors.AccentStart)
                ) {
                    Text("Add All (${detected.size})")
                }
            },
            dismissButton = {
                TextButton(onClick = onDismissBatch) { Text("Cancel", color = OgColors.TextSecondary) }
            }
        )
    }
}
