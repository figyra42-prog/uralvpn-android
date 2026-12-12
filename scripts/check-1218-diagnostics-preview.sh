#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
repo="https://github.com/$GITHUB_REPOSITORY/releases/download"
package=app.uralvpn.next
if curl -fsSL --max-time 25 "$repo/v1.2.18/UralVPN-universal.apk" -o stock.apk; then
  restore=true
else
  curl -fsSL --retry 2 "$repo/v1.2.17/UralVPN-universal.apk" -o stock.apk
  restore=false
fi
adb install -g stock.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r -g delivery/UralVPN-1.2.18-diagnostics-test-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionName=1.2.18-diagnostics-test2' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity" | tee /tmp/diagnostics-activity.txt
grep -Fq 'Status: ok' /tmp/diagnostics-activity.txt
function ui() {
  adb shell uiautomator dump /sdcard/preview-ui.xml >/dev/null &&
  adb exec-out cat /sdcard/preview-ui.xml > /tmp/preview-ui.xml
}
function item_xy() {
  python3 - "$@" <<'PYXY'
import sys, re, xml.etree.ElementTree as ET
targets=set(sys.argv[1:])
for node in ET.parse('/tmp/preview-ui.xml').getroot().iter('node'):
    if node.get('text') not in targets and node.get('content-desc') not in targets:
        continue
    bounds=list(map(int,re.findall(r'\d+',node.get('bounds',''))))
    if len(bounds)==4 and bounds[0]<bounds[2] and bounds[1]<bounds[3]:
        print((bounds[0]+bounds[2])//2, (bounds[1]+bounds[3])//2)
        raise SystemExit(0)
raise SystemExit(1)
PYXY
}
function tap_item() {
  local xy
  for _ in $(seq 1 7); do
    if ui && xy=$(item_xy "$@"); then
      adb shell input tap $xy
      return
    fi
    sleep 1
  done
  cat /tmp/preview-ui.xml >&2
  return 1
}
tap_item 'Menu' 'Меню'
tap_item 'Connection diagnostics' 'Диагностика подключения'
tap_item 'Check' 'Проверить'
tap_item 'Copy report' 'Скопировать отчёт'
for _ in $(seq 1 3); do
  ui
  if item_xy 'Copied' 'Скопировано'; then break; fi
done
item_xy 'Copied' 'Скопировано'
adb shell am force-stop "$package"
if [ "$restore" = true ]; then
  adb install -r stock.apk
  restored=$(adb shell dumpsys package "$package" | tr -d '\r')
  grep -Fq 'versionName=1.2.18' <<<"$restored"
  ! grep -Fq 'versionName=1.2.18-diagnostics-test2' <<<"$restored" || exit 1
  grep -Fq "firstInstallTime=$install_time" <<<"$restored"
fi
