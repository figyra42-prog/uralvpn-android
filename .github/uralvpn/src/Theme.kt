package io.nekohasekai.sfa.compose.theme

import android.app.Activity
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat

// Match the UralVPN website while keeping distinct connection status colors.
private val LightColorScheme =
    lightColorScheme(
        primary = Color(0xFF4F5D32),
        onPrimary = Color(0xFFFFFFFF),
        primaryContainer = Color(0xFFE4E9CA),
        onPrimaryContainer = Color(0xFF212A11),
        secondary = Color(0xFF695535),
        onSecondary = Color(0xFFFFFFFF),
        secondaryContainer = Color(0xFFEDE2C9),
        onSecondaryContainer = Color(0xFF2A1D07),
        tertiary = Color(0xFF395F86),
        onTertiary = Color(0xFFFFFFFF),
        tertiaryContainer = Color(0xFFD4E5FB),
        onTertiaryContainer = Color(0xFF172D45),
        error = Color(0xFFBA1A1A),
        errorContainer = Color(0xFFFFDAD6),
        onError = Color(0xFFFFFFFF),
        onErrorContainer = Color(0xFF410002),
        background = Color(0xFFF4EAD6),
        onBackground = Color(0xFF252624),
        surface = Color(0xFFF4EAD6),
        onSurface = Color(0xFF252624),
        surfaceVariant = Color(0xFFE9E5D6),
        onSurfaceVariant = Color(0xFF4B493F),
        outline = Color(0xFF747164),
        outlineVariant = Color(0xFFC1B59C),
        inverseSurface = Color(0xFF30322B),
        inverseOnSurface = Color(0xFFF4EAD6),
        inversePrimary = Color(0xFFBCC781),
        scrim = Color(0xFF000000),
        surfaceTint = Color(0xFF4F5D32),
        surfaceContainerLowest = Color(0xFFFFFBF2),
        surfaceContainerLow = Color(0xFFFBF5E9),
        surfaceContainer = Color(0xFFF5EDDD),
        surfaceContainerHigh = Color(0xFFEEE4D0),
        surfaceContainerHighest = Color(0xFFE5D9C2),
    )

private val DarkColorScheme =
    darkColorScheme(
        primary = Color(0xFFBCC781),
        onPrimary = Color(0xFF252624),
        primaryContainer = Color(0xFF3D4829),
        onPrimaryContainer = Color(0xFFE4E9CA),
        secondary = Color(0xFFDBC49D),
        onSecondary = Color(0xFF392E1C),
        secondaryContainer = Color(0xFF51432D),
        onSecondaryContainer = Color(0xFFF5E0BA),
        tertiary = Color(0xFF5EA0FF),
        onTertiary = Color(0xFF001B3D),
        tertiaryContainer = Color(0xFF00317A),
        onTertiaryContainer = Color(0xFFCFE1FF),
        error = Color(0xFFFFB4AB),
        errorContainer = Color(0xFF93000A),
        onError = Color(0xFF690005),
        onErrorContainer = Color(0xFFFFDAD6),
        background = Color(0xFF252624),
        onBackground = Color(0xFFF4EAD6),
        surface = Color(0xFF252624),
        onSurface = Color(0xFFF4EAD6),
        surfaceVariant = Color(0xFF45483D),
        onSurfaceVariant = Color(0xFFD8DCCB),
        outline = Color(0xFF929681),
        outlineVariant = Color(0xFF52564B),
        inverseSurface = Color(0xFFF4EAD6),
        inverseOnSurface = Color(0xFF252624),
        inversePrimary = Color(0xFF4F5D32),
        scrim = Color(0xFF000000),
        surfaceTint = Color(0xFFBCC781),
        surfaceContainerLowest = Color(0xFF1C1D1B),
        surfaceContainerLow = Color(0xFF282A25),
        surfaceContainer = Color(0xFF2D3028),
        surfaceContainerHigh = Color(0xFF34382E),
        surfaceContainerHighest = Color(0xFF3D4137),
    )

@Immutable
data class StatusColors(
    val good: Color,
    val medium: Color,
    val bad: Color,
    val info: Color,
)

// Status colors stay distinct from the theme accents.
private val DarkStatusColors =
    StatusColors(
        good = Color(0xFF91CF9E),
        medium = Color(0xFFD3A45E),
        bad = Color(0xFFE88E91),
        info = Color(0xFF5EA0FF),
    )

private val LightStatusColors =
    StatusColors(
        good = Color(0xFF267043),
        medium = Color(0xFF80551C),
        bad = Color(0xFF9C343A),
        info = Color(0xFF0059C8),
    )

val LocalStatusColors = staticCompositionLocalOf { LightStatusColors }

@Composable
fun Theme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    // UralVPN: brand colors always, Material You dynamic color is ignored
    @Suppress("UNUSED_PARAMETER") dynamicColor: Boolean = false,
    content: @Composable () -> Unit,
) {
    val colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme

    val view = LocalView.current
    if (!view.isInEditMode) {
        SideEffect {
            val window = (view.context as? Activity)?.window ?: return@SideEffect
            WindowCompat.getInsetsController(window, view).apply {
                isAppearanceLightStatusBars = !darkTheme
                isAppearanceLightNavigationBars = !darkTheme
            }
        }
    }

    CompositionLocalProvider(LocalStatusColors provides if (darkTheme) DarkStatusColors else LightStatusColors) {
        MaterialTheme(
            colorScheme = colorScheme,
            typography = Typography,
            shapes = Shapes,
            content = content,
        )
    }
}
