#!/usr/bin/env bash
set -euo pipefail

package=app.uralvpn.next
source_apk="$GITHUB_WORKSPACE/baseline/UralVPN-universal.apk"
target_apk="$GITHUB_WORKSPACE/delivery/UralVPN-1.2.12-chain-test.1-universal.apk"

package_state() {
    adb shell dumpsys package "$package" | tr -d '\r'
}

adb install "$source_apk"
before=$(package_state)
grep -Fq 'versionCode=4001177 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb shell am start -W -n "$package/com.v2ray.ang.ui.MainActivity"
sleep 3
adb install -r "$target_apk"
after=$(package_state)
grep -Fq 'versionCode=4001178 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
adb shell am start -W -n "$package/com.v2ray.ang.ui.MainActivity"
sleep 3
adb shell pidof "$package"
echo "Android accepted the signed in-place update from 4001177 to 4001178."
