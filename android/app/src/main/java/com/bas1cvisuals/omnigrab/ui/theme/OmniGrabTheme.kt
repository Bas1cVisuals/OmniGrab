package com.bas1cvisuals.omnigrab.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color

/**
 * OmniGrab Obsidian / Slate Design System — exact visual twin of Windows Desktop v2.0.0.
 */
object OgColors {
    val BgCanvas = Color(0xFF0F1115)
    val BgSurface = Color(0xFF13161C)
    val BgCard = Color(0xFF161A21)
    val BgElevated = Color(0xFF1C212B)
    val BgInset = Color(0xFF0E1116)
    val BorderSubtle = Color(0xFF202530)
    val BorderDefault = Color(0xFF262D3A)
    val BorderHover = Color(0xFF364053)

    val TextPrimary = Color(0xFFE6EAF2)
    val TextSecondary = Color(0xFF98A2B3)
    val TextMuted = Color(0xFF6C7689)

    val AccentStart = Color(0xFF5E6AD2)
    val AccentEnd = Color(0xFF4B7EB8)
    val AccentSoft = Color(0x246370DF)
    val AccentBorder = Color(0x57727FE6)
    val AccentText = Color(0xFFA2AEF0)

    val Success = Color(0xFF42B883)
    val SuccessSoft = Color(0x1F42B883)
    val Warning = Color(0xFFD4A04B)
    val WarningSoft = Color(0x1FD4A04B)
    val Error = Color(0xFFDA6B6B)
    val ErrorSoft = Color(0x1FDA6B6B)

    val PrimaryGradient = Brush.horizontalGradient(listOf(AccentStart, AccentEnd))
}

private val OmniGrabDarkScheme = darkColorScheme(
    primary = OgColors.AccentStart,
    onPrimary = Color(0xFFF4F6FB),
    secondary = OgColors.AccentEnd,
    onSecondary = Color(0xFFF4F6FB),
    background = OgColors.BgCanvas,
    onBackground = OgColors.TextPrimary,
    surface = OgColors.BgSurface,
    onSurface = OgColors.TextPrimary,
    surfaceVariant = OgColors.BgCard,
    onSurfaceVariant = OgColors.TextSecondary,
    outline = OgColors.BorderDefault,
    error = OgColors.Error,
    onError = Color.White
)

@Composable
fun OmniGrabTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = OmniGrabDarkScheme,
        content = content
    )
}
