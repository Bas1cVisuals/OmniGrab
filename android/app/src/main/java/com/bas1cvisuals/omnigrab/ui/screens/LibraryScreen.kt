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
import com.bas1cvisuals.omnigrab.core.DownloadEngine
import com.bas1cvisuals.omnigrab.service.DownloadService
import com.bas1cvisuals.omnigrab.ui.components.*
import com.bas1cvisuals.omnigrab.ui.theme.OgColors

@Composable
fun LibraryScreen() {
    val context = LocalContext.current
    val history by DownloadEngine.history.collectAsState()
    var query by remember { mutableStateOf("") }
    var kindFilter by remember { mutableStateOf("All") }

    val filtered = remember(history, query, kindFilter) {
        val q = query.trim().lowercase()
        history.filter { entry ->
            val kindOk = when (kindFilter) {
                "Video" -> !entry.isAudio
                "Audio" -> entry.isAudio
                else -> true
            }
            val queryOk = q.isEmpty() ||
                entry.title.lowercase().contains(q) ||
                entry.extractor.lowercase().contains(q) ||
                entry.url.lowercase().contains(q)
            kindOk && queryOk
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
                    Text("Library", color = OgColors.TextPrimary, fontSize = 23.sp, fontWeight = FontWeight.Bold)
                    Text("${history.size} saved locally · 100% offline history", color = OgColors.TextMuted, fontSize = 11.5.sp)
                }
                if (history.isNotEmpty()) {
                    TextButton(onClick = { DownloadEngine.clearHistory() }) {
                        Text("Clear", color = Color(0xFFE49A9A), fontSize = 12.sp)
                    }
                }
            }
        }

        item {
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                placeholder = { Text("Search titles, sites, or URLs...", color = OgColors.TextMuted, fontSize = 13.sp) },
                leadingIcon = { Icon(Icons.Outlined.Search, null, tint = OgColors.TextMuted, modifier = Modifier.size(18.dp)) },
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
                modifier = Modifier.fillMaxWidth()
            )
        }

        item {
            Row(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                listOf("All", "Video", "Audio").forEach { name ->
                    OgChip(name, kindFilter == name) { kindFilter = name }
                }
            }
        }

        if (filtered.isEmpty()) {
            item {
                EmptyStateCard(
                    icon = Icons.Outlined.History,
                    title = "No saved downloads yet",
                    subtitle = "Completed downloads appear here for instant open, share, or re-grab."
                )
            }
        } else {
            items(filtered, key = { it.taskId + it.completedAt }) { entry ->
                HistoryRowCard(
                    entry = entry,
                    onOpen = { openFileSafely(context, entry.outputPath) },
                    onShare = { shareFileSafely(context, entry.outputPath) },
                    onRedownload = {
                        DownloadEngine.enqueue(entry.url, entry.presetId)
                        DownloadService.ensureRunning(context)
                        Toast.makeText(context, "Added back to queue", Toast.LENGTH_SHORT).show()
                    },
                    onDelete = { DownloadEngine.deleteHistoryItem(entry.taskId) }
                )
            }
        }
    }
}
