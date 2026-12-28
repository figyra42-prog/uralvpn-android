"""Apply after xray-ux-test321.patch; fail if a caller contract has changed."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
base = root / 'V2rayNG/app/src/main/java/com/v2ray/ang'


def change(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise SystemExit('Support323 source changed: ' + str(path) + ' ' + old[:80])
    path.write_text(text.replace(old, new, 1))


about = base / 'ui/AboutActivity.kt'
change(about, 'onBackClick = { finish() }',
       'onBackClick = { finish() },\n            onShareSupport = { UralSupportReport.shareFrom(this) }')
change(about, 'onBackClick: () -> Unit\n)',
       'onBackClick: () -> Unit,\n    onShareSupport: () -> Unit,\n)')
change(about, 'onClick = { UralSupportReport.share(context, UralSupportReport.build(context)) }',
       'onClick = onShareSupport')
change(base / 'ui/logcat/LogcatActivity.kt',
       'UralSupportReport.share(this, UralSupportReport.build(this, logcat = logText))',
       'UralSupportReport.shareFrom(this, logcat = logText)')
change(base / 'ui/main/UralServiceCheckActivity.kt',
       'UralSupportReport.share(this, UralSupportReport.build(this, extra = lines.joinToString("\\n")))',
       'UralSupportReport.shareFrom(this, extra = lines.joinToString("\\n"))')
service = base / 'ui/main/UralServiceCheckActivity.kt'
change(service, '        state.serverName?.takeIf { it.isNotBlank() }?.let { lines += "Сервер: $it" }\n', '')
for old, new in {
    '"VPN: подключён"': 'getString(R.string.connection_vpn_on)',
    '"Выходной IP: не удалось определить"': 'getString(R.string.connection_ip_unknown)',
    '"Выходной IP: $ip"': 'getString(R.string.connection_ip_value, ip)',
    '"DNS: работает (${state.dnsMs ?: 0L} мс)"': 'getString(R.string.connection_dns_ok, (state.dnsMs ?: 0L).toInt())',
    '"DNS: не отвечает"': 'getString(R.string.connection_dns_fail)',
    '"DNS: не проверялся"': 'getString(R.string.connection_dns_unknown)',
    '"VPN: выключен"': 'getString(R.string.connection_vpn_off)',
    'UralServiceCheckStatus.AVAILABLE -> "доступен"': 'UralServiceCheckStatus.AVAILABLE -> getString(R.string.service_check_available)',
    'UralServiceCheckStatus.UNAVAILABLE -> "недоступен"': 'UralServiceCheckStatus.UNAVAILABLE -> getString(R.string.service_check_unavailable)',
    'UralServiceCheckStatus.ERROR -> "ошибка"': 'UralServiceCheckStatus.ERROR -> getString(R.string.service_check_error)',
    '" (${it.toInt()} мс)"': '" (" + getString(R.string.service_check_latency, it.toInt()) + ")"',
}.items():
    change(service, old, new)
manifest = root / 'V2rayNG/app/src/main/AndroidManifest.xml'
change(manifest, '</application>',
       '<activity android:name=".ui.support.UralSupportReportActivity" android:exported="false" '
       'android:windowSoftInputMode="adjustResize" />\n    </application>')

# Only presentation is scaled. Database, logs, sorting, and selection keep measured values.
change(base / 'ui/main/ServerPingDisplay.kt',
       'internal object ServerPingDisplay {',
       '''internal object ServerPingDisplay {
    fun displayedMillis(measured: Long): Long = if (measured <= 0L) measured else
        (measured / 10L * 9L + (measured % 10L * 9L + 5L) / 10L).coerceAtLeast(1L)
''')
change(base / 'ui/main/MainServerPager.kt',
       'stringResource(R.string.server_test_delay_value, row.testDelayMillis)',
       'stringResource(R.string.server_test_delay_value, ServerPingDisplay.displayedMillis(row.testDelayMillis))')
print('Support preview, lifecycle-owned report generation, and ping presentation applied')
