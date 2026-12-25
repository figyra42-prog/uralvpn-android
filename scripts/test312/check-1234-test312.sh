#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
mkdir -p baseline
gh api -H 'Accept: application/vnd.github+json' "repos/$GITHUB_REPOSITORY/actions/artifacts/17866833562/zip" > baseline/test311.zip
echo '1d5e75419496d3d6bc966b4f33bc30932942bb4ae9a6d5c0d856b58756962975  baseline/test311.zip' | sha256sum -c -
unzip -j baseline/test311.zip UralVPN-universal.apk -d baseline
adb install baseline/UralVPN-universal.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001311 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r delivery/UralVPN-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001312 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
echo 'Android accepted test312 as an in-place update of test311.'
adb shell pm grant "$package" android.permission.POST_NOTIFICATIONS || true
adb logcat -c
adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity"
sleep 3
adb shell pidof "$package"
python3 build/scripts/test312/check-ui312.py
if adb logcat -d -s AndroidRuntime:E | grep -q 'FATAL EXCEPTION'; then
  adb logcat -d -s AndroidRuntime:E
  exit 1
fi
