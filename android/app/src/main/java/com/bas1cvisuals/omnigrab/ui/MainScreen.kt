package com.bas1cvisuals.omnigrab.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.bas1cvisuals.omnigrab.core.DownloadEngine
import com.bas1cvisuals.omnigrab.ui.screens.*
import com.bas1cvisuals.omnigrab.ui.theme.OgColors

@Composable
fun MainScreen() {
    var selectedTab by remember { mutableIntStateOf(0) }
    var showBatchDialog by remember { mutableStateOf(false) }
    val tasks by DownloadEngine.tasks.collectAsState()
    val activeCount = remember(tasks) { tasks.count { it.status.isActive } }

    Scaffold(
        containerColor = OgColors.BgCanvas,
        bottomBar = {
            NavigationBar(
                containerColor = OgColors.BgSurface,
                tonalElevation = 0.dp
            ) {
                NavigationBarItem(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    icon = { Icon(Icons.Outlined.Download, contentDescription = "Grab") },
                    label = { Text("Grab", fontSize = 11.sp) },
                    colors = navColors()
                )
                NavigationBarItem(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    icon = {
                        BadgedBox(badge = {
                            if (activeCount > 0) {
                                Badge(containerColor = OgColors.AccentStart) { Text("$activeCount") }
                            }
                        }) {
                            Icon(Icons.Outlined.Layers, contentDescription = "Queue")
                        }
                    },
                    label = { Text("Queue", fontSize = 11.sp) },
                    colors = navColors()
                )
                NavigationBarItem(
                    selected = selectedTab == 2,
                    onClick = { selectedTab = 2 },
                    icon = { Icon(Icons.Outlined.History, contentDescription = "Library") },
                    label = { Text("Library", fontSize = 11.sp) },
                    colors = navColors()
                )
                NavigationBarItem(
                    selected = selectedTab == 3,
                    onClick = { selectedTab = 3 },
                    icon = { Icon(Icons.Outlined.Settings, contentDescription = "Settings") },
                    label = { Text("Settings", fontSize = 11.sp) },
                    colors = navColors()
                )
            }
        }
    ) { padding ->
        Box(modifier = Modifier.padding(padding)) {
            when (selectedTab) {
                0 -> DownloadScreen(
                    onOpenQueue = { selectedTab = 1 },
                    onOpenBatch = { selectedTab = 1; showBatchDialog = true }
                )
                1 -> QueueScreen(
                    showBatchDialog = showBatchDialog,
                    onDismissBatch = { showBatchDialog = false },
                    onOpenBatch = { showBatchDialog = true }
                )
                2 -> LibraryScreen()
                3 -> SettingsScreen()
            }
        }
    }
}

@Composable
private fun navColors() = NavigationBarItemDefaults.colors(
    selectedIconColor = OgColors.AccentText,
    selectedTextColor = OgColors.TextPrimary,
    indicatorColor = OgColors.AccentSoft,
    unselectedIconColor = OgColors.TextMuted,
    unselectedTextColor = OgColors.TextMuted
)
