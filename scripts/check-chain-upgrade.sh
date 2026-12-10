#!/usr/bin/env bash
set -euo pipefail

package=app.uralvpn.next
source_apk="$GITHUB_WORKSPACE/baseline/UralVPN-universal.apk"
target_apk="$GITHUB_WORKSPACE/delivery/UralVPN-1.2.12-chain-test.1-universal.apk"

package_state() {
    adb shell dumpsys package "$package" | tr -d '\r'
}

assert_profile_visible() {
    for attempt in 1 2 3 4; do
        if timeout 12 adb shell uiautomator dump /sdcard/upgrade-window.xml >/dev/null &&
            adb shell cat /sdcard/upgrade-window.xml | grep -F 'ChainUpgradeFixture' >/dev/null; then
            return
        fi
        sleep 1
    done
    echo "The existing test profile was not visible" >&2
    adb shell dumpsys activity activities | sed -n '/topResumedActivity/p'
    return 1
}

adb install -g "$source_apk"
before=$(package_state)
grep -Fq 'versionCode=4001177 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity"
adb shell am start -W -n "$package/com.v2ray.ang.ui.UrlSchemeActivity" \
    -a android.intent.action.SEND -t text/plain \
    --es android.intent.extra.TEXT 'socks://10.0.2.2:19082#ChainUpgradeFixture'
assert_profile_visible
adb install -r "$target_apk"
after=$(package_state)
grep -Fq 'versionCode=4001178 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity"
assert_profile_visible
adb shell pidof "$package"
echo "Android accepted the signed in-place update from 4001177 to 4001178."
