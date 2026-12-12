#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
curl -fsSL --retry 3 "https://github.com/$GITHUB_REPOSITORY/releases/download/v1.2.17/UralVPN-universal.apk" -o stock.apk
adb install stock.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001197 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r delivery/UralVPN-1.2.17-ridge-test-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionName=1.2.17-ridge-test' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity" | tee /tmp/ridge-start.txt
grep -Fq 'Status: ok' /tmp/ridge-start.txt
sleep 3
adb shell pidof "$package"
adb shell am force-stop "$package"
adb install -r stock.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionName=1.2.17' <<<"$after"
! grep -Fq 'versionName=1.2.17-ridge-test' <<<"$after" || exit 1
grep -Fq "firstInstallTime=$install_time" <<<"$after"
