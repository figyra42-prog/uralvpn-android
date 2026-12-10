#!/usr/bin/env bash
set -euo pipefail

package=app.uralvpn.next
source_apk="$GITHUB_WORKSPACE/baseline/UralVPN-universal.apk"
target_apk="$GITHUB_WORKSPACE/delivery/UralVPN-1.2.12-chain-test.1-universal.apk"
data_dir="/data/user/0/$package"
profile_marker=ChainUpgradeFixture

package_state() {
    adb shell dumpsys package "$package" | tr -d '\r'
}

adb root
adb wait-for-device
adb install -g "$source_apk"
before=$(package_state)
grep -Fq 'versionCode=4001177 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
timeout 20 adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity"
timeout 20 adb shell am start -W -n "$package/com.v2ray.ang.ui.UrlSchemeActivity" \
    -a android.intent.action.SEND -t text/plain \
    --es android.intent.extra.TEXT 'vless://11111111-2222-4333-8444-555555555555@192.0.2.77:443?security=tls#ChainUpgradeFixture'
sleep 3
existing_profile=$(adb shell "grep -arl '$profile_marker' '$data_dir/files' 2>/dev/null | head -1" | tr -d '\r')
adb shell "echo preserve-on-upgrade > '$data_dir/files/upgrade-test-marker'"
adb install -r "$target_apk"
after=$(package_state)
grep -Fq 'versionCode=4001178 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
test "$(adb shell cat "$data_dir/files/upgrade-test-marker" | tr -d '\r')" = preserve-on-upgrade
timeout 20 adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity"
adb shell pidof "$package"
echo "Android accepted the signed in-place update and preserved app data."
if [[ -n "$existing_profile" ]]; then
    adb shell "grep -aq '$profile_marker' '$existing_profile'"
    echo "The existing synthetic VLESS profile survived the update."
else
    echo "The baseline did not store the synthetic profile marker before the upgrade."
fi
