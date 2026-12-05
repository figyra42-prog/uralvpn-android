#!/usr/bin/env python3
# UralVPN: the subscription card shows when the subscription was last updated (also by the background
# refresh), so that the background update can be seen: "Обновлено: сегодня 14:32".
# Also a red warning line when 3 days or less are left before the end of the subscription.
# Usage: patch_card.py <sfa-root>
import sys

root = sys.argv[1]
home = root + "/app/src/main/java/io/nekohasekai/sfa/compose/screen/dashboard/UralHomeScreen.kt"
h = open(home).read()

# Light theme: remove the white highlight and keep a subtle lime tint.
# Read the actual app palette so a manual theme override is respected.
imp = "import androidx.compose.ui.graphics.compositeOver\n"
assert h.count(imp) == 1, "card graphics import not found"
h = h.replace(imp, imp + "import androidx.compose.ui.graphics.luminance\n", 1)
old = """    Surface(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 2.dp, vertical = 6.dp),
        shape = MaterialTheme.shapes.medium,
        color = MaterialTheme.colorScheme.surfaceContainerHighest,
        shadowElevation = 18.dp,
        border = BorderStroke(1.dp, raisedRim()),
    ) {
        Column(Modifier.background(raisedBrush(MaterialTheme.colorScheme.surfaceContainerHighest)).padding(start = 8.dp, end = 8.dp, top = 2.dp, bottom = 10.dp)) {
"""
new = """    val colors = MaterialTheme.colorScheme
    val lightTheme = colors.background.luminance() > 0.5f
    val cardBackground = if (lightTheme) {
        lerp(colors.surfaceContainerHighest, colors.primaryContainer, 0.25f)
    } else {
        colors.surfaceContainerHighest
    }
    val cardBrush: Brush = if (lightTheme) {
        Brush.verticalGradient(listOf(cardBackground, lerp(cardBackground, colors.primary, 0.06f)))
    } else {
        raisedBrush(cardBackground)
    }
    val cardRim: Brush = if (lightTheme) SolidColor(colors.outline.copy(alpha = 0.65f)) else raisedRim()
    Surface(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 2.dp, vertical = 6.dp),
        shape = MaterialTheme.shapes.medium,
        color = cardBackground,
        shadowElevation = 18.dp,
        border = BorderStroke(1.dp, cardRim),
    ) {
        Column(Modifier.background(cardBrush).padding(start = 8.dp, end = 8.dp, top = 2.dp, bottom = 10.dp)) {
"""
assert h.count(old) == 1, "subscription card surface not found"
h = h.replace(old, new, 1)

sig = "    info: SubInfo,\n    fallbackTitle: String,\n    collapsed: Boolean,\n"
assert h.count(sig) == 1, "card signature not found"
h = h.replace(sig, "    info: SubInfo,\n    fallbackTitle: String,\n    lastUpdated: Long,\n    collapsed: Boolean,\n", 1)

call = "                    info = value,\n                    fallbackTitle = profile?.name.orEmpty(),\n"
assert h.count(call) == 1, "card call not found"
h = h.replace(call, call + "                    lastUpdated = profile?.typed?.lastUpdated?.time ?: 0L,\n", 1)

anchor = "                info.fraction?.let { fraction ->\n"
assert h.count(anchor) == 1, "fraction anchor not found"
h = h.replace(anchor, """                io.nekohasekai.sfa.bg.UralExpiryWork.daysLeft(info.expireSeconds)?.let { leftDays ->
                    if (leftDays <= 3) {
                        Spacer(Modifier.height(4.dp))
                        val expiryContext = androidx.compose.ui.platform.LocalContext.current
                        Text(
                            text = "⚠ " + io.nekohasekai.sfa.bg.UralExpiryWork.text(leftDays) + " Продлите её в боте ›",
                            style = MaterialTheme.typography.bodySmall,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.error,
                            textDecoration = androidx.compose.ui.text.style.TextDecoration.Underline,
                            modifier = Modifier.clickable {
                                io.nekohasekai.sfa.bg.UralExpiryWork.openBot(expiryContext)
                            },
                        )
                    }
                }
                if (lastUpdated > 0L) {
                    Spacer(Modifier.height(2.dp))
                    Text(
                        text = "Обновлено: " + uralUpdatedAt(lastUpdated),
                        style = MaterialTheme.typography.bodySmall,
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                    )
                }
""" + anchor, 1)

h += '''
// "сегодня 14:32" / "вчера 09:05" / "12.11 21:40" in the phone's time zone
private fun uralUpdatedAt(millis: Long): String {
    val time = java.text.SimpleDateFormat("HH:mm", java.util.Locale.getDefault()).format(java.util.Date(millis))
    val then = java.util.Calendar.getInstance().apply { timeInMillis = millis }
    val now = java.util.Calendar.getInstance()
    val days = (now.get(java.util.Calendar.YEAR) * 366 + now.get(java.util.Calendar.DAY_OF_YEAR)) -
        (then.get(java.util.Calendar.YEAR) * 366 + then.get(java.util.Calendar.DAY_OF_YEAR))
    return when (days) {
        0 -> "сегодня $time"
        1 -> "вчера $time"
        else -> java.text.SimpleDateFormat("dd.MM", java.util.Locale.getDefault()).format(java.util.Date(millis)) + " " + time
    }
}
'''
open(home, "w").write(h)
print("last update time in the card; theme-aware card styling")
