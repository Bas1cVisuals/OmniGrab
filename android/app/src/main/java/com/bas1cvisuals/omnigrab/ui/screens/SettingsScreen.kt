package com.bas1cvisuals.omnigrab.ui.screens

import android.widget.Toast
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.bas1cvisuals.omnigrab.core.*
import com.bas1cvisuals.omnigrab.ui.components.GradientPrimaryButton
import com.bas1cvisuals.omnigrab.ui.components.OgChip
import com.bas1cvisuals.omnigrab.ui.theme.OgColors
import kotlinx.coroutines.launch

@Composable
fun SettingsScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val engineState by DownloadEngine.engineState.collectAsState()
    val settings by DownloadEngine.settings.collectAsState()
    val updating by DownloadEngine.updatingEngine.collectAsState()
    val logs by DownloadEngine.logs.collectAsState()
    var showLogs by remember { mutableStateOf(false) }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        item {
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text("Settings", color = OgColors.TextPrimary, fontSize = 23.sp, fontWeight = FontWeight.Bold)
                Text("100% local, zero telemetry, hardened security.", color = OgColors.TextMuted, fontSize = 11.5.sp)
            }
        }

        // Security Card
        item {
            Surface(
                shape = RoundedCornerShape(14.dp),
                color = OgColors.BgCard,
                border = BorderStroke(1.dp, OgColors.BorderDefault),
                modifier = Modifier.fillMaxWidth()
            ) {
                Row(modifier = Modifier.padding(14.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Icon(Icons.Outlined.Shield, null, tint = OgColors.Success, modifier = Modifier.size(22.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                        Text("SecurityGuard Active", color = OgColors.TextPrimary, fontSize = 13.5.sp, fontWeight = FontWeight.SemiBold)
                        Text(
                            "Strict URL validation, blocked dangerous flags (--exec/--config/--plugin-dirs), atomic .part writes, SSRF redirect guard, secret log redaction & executable auto-open blocking.",
                            color = OgColors.TextMuted,
                            fontSize = 11.5.sp
                        )
                    }
                }
            }
        }

        // Engine Updater Card
        item {
            Surface(
                shape = RoundedCornerShape(14.dp),
                color = OgColors.BgCard,
                border = BorderStroke(1.dp, OgColors.BorderDefault),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("ENGINE & UPDATES", color = OgColors.TextMuted, fontSize = 10.5.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.9.sp)
                    val verTxt = when (val st = engineState) {
                        EngineState.Initializing -> "Initializing yt-dlp + FFmpeg + aria2c..."
                        is EngineState.Ready -> "yt-dlp ${st.version} · FFmpeg + aria2c bundled"
                        is EngineState.Error -> "Error: ${st.message}"
                    }
                    Text(verTxt, color = OgColors.TextSecondary, fontSize = 12.5.sp)
                    ToggleRow("Use Nightly channel (fastest site fixes)", settings.nightlyUpdates) {
                        DownloadEngine.updateSettings(settings.copy(nightlyUpdates = it))
                    }
                    GradientPrimaryButton(
                        text = if (updating) "Updating yt-dlp..." else "Update yt-dlp Now",
                        icon = Icons.Outlined.Refresh,
                        enabled = !updating,
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            scope.launch {
                                val r = DownloadEngine.updateEngine(settings.nightlyUpdates)
                                val msg = r.getOrElse { it.message ?: "Update failed" }
                                Toast.makeText(context, msg, Toast.LENGTH_LONG).show()
                            }
                        }
                    )
                }
            }
        }

        // Queue & Speed
        item {
            Surface(
                shape = RoundedCornerShape(14.dp),
                color = OgColors.BgCard,
                border = BorderStroke(1.dp, OgColors.BorderDefault),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("SPEED & QUEUE", color = OgColors.TextMuted, fontSize = 10.5.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.9.sp)
                    Text("Simultaneous downloads (${settings.maxParallelDownloads})", color = OgColors.TextSecondary, fontSize = 12.5.sp)
                    Row(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                        listOf(1, 2, 3, 4).forEach { n ->
                            OgChip("$n", settings.maxParallelDownloads == n) {
                                DownloadEngine.updateSettings(settings.copy(maxParallelDownloads = n))
                            }
                        }
                    }
                    ToggleRow("Multi-connection aria2c acceleration", settings.useAria2c) {
                        DownloadEngine.updateSettings(settings.copy(useAria2c = it))
                    }
                    ToggleRow("Clipboard link detection banner", settings.clipboardBanner) {
                        DownloadEngine.updateSettings(settings.copy(clipboardBanner = it))
                    }
                    ToggleRow("Embed thumbnail cover art", settings.embedThumbnail) {
                        DownloadEngine.updateSettings(settings.copy(embedThumbnail = it))
                    }
                    ToggleRow("Embed media metadata", settings.embedMetadata) {
                        DownloadEngine.updateSettings(settings.copy(embedMetadata = it))
                    }
                    ToggleRow("Skip sponsors (SponsorBlock)", settings.sponsorBlockRemove) {
                        DownloadEngine.updateSettings(settings.copy(sponsorBlockRemove = it))
                    }
                    ToggleRow("Embed subtitles by default", settings.embedSubtitles) {
                        DownloadEngine.updateSettings(settings.copy(embedSubtitles = it))
                    }
                }
            }
        }

        // Console Logs Accordion
        item {
            Surface(
                shape = RoundedCornerShape(14.dp),
                color = OgColors.BgCard,
                border = BorderStroke(1.dp, OgColors.BorderDefault),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                        Text("CONSOLE LOGS (${logs.size})", color = OgColors.TextMuted, fontSize = 10.5.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.9.sp, modifier = Modifier.weight(1f))
                        TextButton(onClick = { showLogs = !showLogs }) {
                            Text(if (showLogs) "Hide" else "Show", color = OgColors.AccentText, fontSize = 12.sp)
                        }
                        if (showLogs && logs.isNotEmpty()) {
                            TextButton(onClick = { DownloadEngine.clearLogs() }) {
                                Text("Clear", color = OgColors.TextMuted, fontSize = 12.sp)
                            }
                        }
                    }
                    if (showLogs) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .background(OgColors.BgInset, RoundedCornerShape(9.dp))
                                .padding(10.dp),
                            verticalArrangement = Arrangement.spacedBy(3.dp)
                        ) {
                            logs.takeLast(30).forEach { line ->
                                Text(
                                    text = line,
                                    color = OgColors.TextSecondary,
                                    fontFamily = FontFamily.Monospace,
                                    fontSize = 10.sp
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ToggleRow(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
        modifier = Modifier.fillMaxWidth()
    ) {
        Text(label, color = OgColors.TextSecondary, fontSize = 13.sp, modifier = Modifier.weight(1f))
        Switch(
            checked = checked,
            onCheckedChange = onChange,
            colors = SwitchDefaults.colors(
                checkedThumbColor = OgColors.TextPrimary,
                checkedTrackColor = OgColors.AccentStart,
                uncheckedThumbColor = OgColors.TextMuted,
                uncheckedTrackColor = OgColors.BgInset,
                uncheckedBorderColor = OgColors.BorderDefault
            )
        )
    }
}
