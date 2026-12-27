package com.bas1cvisuals.omnigrab

import android.content.Intent
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.bas1cvisuals.omnigrab.core.*
import com.bas1cvisuals.omnigrab.service.DownloadService
import com.bas1cvisuals.omnigrab.ui.components.GradientPrimaryButton
import com.bas1cvisuals.omnigrab.ui.components.OgChip
import com.bas1cvisuals.omnigrab.ui.theme.OgColors
import com.bas1cvisuals.omnigrab.ui.theme.OmniGrabTheme

/**
 * Floating translucent Quick-Grab Bottom Sheet launched directly from Android's Share Menu.
 * Lets users grab YouTube/Instagram/X/Reddit/Chrome links in 1 tap without leaving their app.
 */
class QuickShareActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val sharedText = if (intent?.action == Intent.ACTION_SEND) {
            intent.getStringExtra(Intent.EXTRA_TEXT).orEmpty()
        } else ""
        val urls = SecurityGuard.extractUrls(sharedText)

        if (urls.isEmpty()) {
            Toast.makeText(this, "No valid HTTP/HTTPS link found", Toast.LENGTH_SHORT).show()
            finish()
            return
        }

        setContent {
            OmniGrabTheme {
                val settings by DownloadEngine.settings.collectAsState()
                var presetId by remember(settings.defaultPresetId) { mutableStateOf(settings.defaultPresetId) }
                var playlist by remember { mutableStateOf(false) }

                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(Color.Transparent)
                        .clickable(
                            interactionSource = remember { MutableInteractionSource() },
                            indication = null
                        ) { finish() },
                    contentAlignment = Alignment.BottomCenter
                ) {
                    Surface(
                        shape = RoundedCornerShape(topStart = 22.dp, topEnd = 22.dp),
                        color = OgColors.BgCard,
                        border = BorderStroke(1.dp, OgColors.BorderDefault),
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable(
                                interactionSource = remember { MutableInteractionSource() },
                                indication = null
                            ) {}
                    ) {
                        Column(
                            modifier = Modifier.padding(horizontal = 20.dp, vertical = 18.dp),
                            verticalArrangement = Arrangement.spacedBy(14.dp)
                        ) {
                            // Drag pill
                            Box(
                                modifier = Modifier
                                    .align(Alignment.CenterHorizontally)
                                    .size(width = 38.dp, height = 4.dp)
                                    .background(OgColors.BorderHover, RoundedCornerShape(2.dp))
                            )
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Icon(Icons.Outlined.Download, null, tint = OgColors.AccentText, modifier = Modifier.size(20.dp))
                                Text("Quick Grab", color = OgColors.TextPrimary, fontSize = 18.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                                IconButton(onClick = { finish() }, modifier = Modifier.size(28.dp)) {
                                    Icon(Icons.Outlined.Close, null, tint = OgColors.TextMuted, modifier = Modifier.size(18.dp))
                                }
                            }
                            Text(
                                text = if (urls.size == 1) SecurityGuard.redactUrl(urls.first()) else "${urls.size} links detected",
                                color = OgColors.TextSecondary,
                                fontSize = 12.sp,
                                maxLines = 2,
                                overflow = TextOverflow.Ellipsis
                            )
                            Row(
                                modifier = Modifier.horizontalScroll(rememberScrollState()),
                                horizontalArrangement = Arrangement.spacedBy(7.dp)
                            ) {
                                Presets.QUICK_IDS.forEach { pid ->
                                    OgChip(Presets.byId(pid).shortLabel, presetId == pid) { presetId = pid }
                                }
                            }
                            OgChip("Include Playlist", playlist) { playlist = !playlist }
                            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                                OutlinedButton(
                                    onClick = {
                                        startActivity(Intent(this@QuickShareActivity, MainActivity::class.java))
                                        finish()
                                    },
                                    shape = RoundedCornerShape(11.dp),
                                    border = BorderStroke(1.dp, OgColors.BorderDefault),
                                    modifier = Modifier.height(46.dp).weight(1f)
                                ) {
                                    Text("Open App", color = OgColors.TextPrimary, fontSize = 13.sp)
                                }
                                GradientPrimaryButton(
                                    text = if (urls.size > 1) "Grab ${urls.size} Links" else "Grab Now",
                                    icon = Icons.Outlined.Download,
                                    modifier = Modifier.weight(1.35f),
                                    onClick = {
                                        if (urls.size > 1) {
                                            DownloadEngine.enqueueBatch(urls, presetId, playlist)
                                        } else {
                                            DownloadEngine.enqueue(urls.first(), presetId, downloadPlaylist = playlist)
                                        }
                                        DownloadService.ensureRunning(this@QuickShareActivity)
                                        Toast.makeText(
                                            this@QuickShareActivity,
                                            if (urls.size > 1) "Queued ${urls.size} downloads" else "Downloading in background...",
                                            Toast.LENGTH_SHORT
                                        ).show()
                                        finish()
                                    }
                                )
                            }
                            Spacer(Modifier.height(6.dp))
                        }
                    }
                }
            }
        }
    }
}
