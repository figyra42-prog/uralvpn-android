#!/usr/bin/env python3
"""Show a clear warning when a subscription uses a format removed in Xray 26.12+."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(path, replacements):
    text = path.read_text(encoding="utf-8")
    for old, new in replacements:
        if old not in text:
            raise SystemExit(f"legacy-format-warning: anchor not found in {path.name}: {old[:80]!r}")
        if text.count(old) != 1:
            raise SystemExit(f"legacy-format-warning: ambiguous anchor in {path.name}: {old[:80]!r}")
        text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8")


def add_string(path, value):
    text = path.read_text(encoding="utf-8")
    if 'name="toast_legacy_subscription_format"' in text:
        return
    lines = text.splitlines(True)
    for i, line in enumerate(lines):
        if 'name="toast_vless_encryption_required"' in line:
            lines.insert(i + 1, f'    <string name="toast_legacy_subscription_format">{value}</string>\n')
            break
    else:
        raise SystemExit(f"legacy-format-warning: string anchor missing in {path}")
    path.write_text("".join(lines), encoding="utf-8")


sources = root / "V2rayNG/app/src/main/java/com/v2ray/ang"
edit(sources / "core/ProfileValidationResult.kt", [
    (
        '''internal fun isUnencryptedVlessError(message: String?): Boolean =
    message?.contains("vless without TLS or other encryption is prohibited", ignoreCase = true) == true
''',
        '''internal fun isUnencryptedVlessError(message: String?): Boolean =
    message?.contains("vless without TLS or other encryption is prohibited", ignoreCase = true) == true

internal fun isLegacySubscriptionError(message: String?): Boolean {
    val text = message?.lowercase() ?: return false
    return text.contains("has been removed and migrated") ||
        text.contains("has been removed. please update your config") ||
        text.contains("settings.vnext") ||
        text.contains("settings.servers") ||
        text.contains("allowinsecure")
}
''',
    ),
    (
        '''    "vless" -> R.string.toast_vless_encryption_required
''',
        '''    "vless" -> R.string.toast_vless_encryption_required
    "legacy" -> R.string.toast_legacy_subscription_format
''',
    ),
])

edit(sources / "core/CoreServiceManager.kt", [
    (
        '''                            if (isUnencryptedVlessError(e.message)) {
                                pendingResult.resultData = "vless"
                            }
''',
        '''                            if (isUnencryptedVlessError(e.message)) {
                                pendingResult.resultData = "vless"
                            } else if (isLegacySubscriptionError(e.message)) {
                                pendingResult.resultData = "legacy"
                            }
''',
    ),
])

edit(sources / "ui/main/MainViewModel.kt", [
    (
        'import com.v2ray.ang.core.isUnencryptedVlessError\n',
        'import com.v2ray.ang.core.isLegacySubscriptionError\nimport com.v2ray.ang.core.isUnencryptedVlessError\n',
    ),
    (
        '                    !event.message.isNullOrBlank() -> toastError(event.message)\n',
        '                    isLegacySubscriptionError(event.message) -> toastError(R.string.toast_legacy_subscription_format)\n                    !event.message.isNullOrBlank() -> toastError(event.message)\n',
    ),
])

res = root / "V2rayNG/app/src/main/res"
add_string(res / "values/strings.xml",
           "Subscription uses an outdated format that the current Xray core no longer supports. Contact your subscription provider for an update or switch to another provider.")
add_string(res / "values-ru/strings.xml",
           "Подписка использует устаревший формат, который текущее ядро Xray больше не поддерживает. Обратитесь к поставщику подписки за обновлением или смените его.")
print("legacy subscription warning installed")
