package com.armi.watch.ui.theme

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.wear.compose.material.Colors
import androidx.wear.compose.material.MaterialTheme

@Immutable
data class ArmiWatchPalette(
    val background: Color = Color(0xFFF6FBFF),
    val surface: Color = Color(0xFFFFFFFF),
    val emergencySurface: Color = Color(0xFFFFF1F2),
    val highSurface: Color = Color(0xFFFFF8E6),
    val normalSurface: Color = Color(0xFFFFFFFF),
    val primaryText: Color = Color(0xFF102033),
    val secondaryText: Color = Color(0xFF5F6F82),
    val border: Color = Color(0xFFDCEAF5),
    val emergencyText: Color = Color(0xFFC01048),
    val highText: Color = Color(0xFF9A6700),
    val primaryAction: Color = Color(0xFF1D4ED8),
    val primaryActionText: Color = Color(0xFFFFFFFF),
)

val LocalArmiWatchPalette = staticCompositionLocalOf { ArmiWatchPalette() }

@Composable
fun ArmiWatchTheme(content: @Composable () -> Unit) {
    val palette = ArmiWatchPalette()
    val colors = Colors(
        primary = palette.primaryAction,
        primaryVariant = palette.primaryAction,
        secondary = palette.secondaryText,
        secondaryVariant = palette.secondaryText,
        error = palette.emergencyText,
        onPrimary = palette.primaryActionText,
        onSecondary = palette.primaryText,
        onError = palette.primaryActionText,
        background = palette.background,
        onBackground = palette.primaryText,
        surface = palette.surface,
        onSurface = palette.primaryText,
    )

    androidx.compose.runtime.CompositionLocalProvider(
        LocalArmiWatchPalette provides palette,
    ) {
        MaterialTheme(
            colors = colors,
            content = content,
        )
    }
}
