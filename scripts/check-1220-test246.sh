#!/usr/bin/env bash
set -euo pipefail

cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
mkdir -p baseline
curl -fsSL --retry 2 "https://github.com/$GITHUB_REPOSITORY/releases/download/v1.2.20/UralVPN-universal.apk" -o baseline/UralVPN-universal.apk
adb install baseline/UralVPN-universal.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001231 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r delivery/UralVPN-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001246 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
echo 'Android accepted the adaptive-layout build as an in-place update of 1.2.20.'

# Launch the main screen and rotate portrait -> landscape -> portrait; catch startup or rotation crashes.
adb shell pm grant "$package" android.permission.POST_NOTIFICATIONS || true
adb logcat -c
adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity"
sleep 4
assert_running() {
  pid=$(adb shell pidof "$package" | tr -d '\r')
  if [ -z "$pid" ]; then
    echo "App process is not running: $1"
    adb logcat -d -s AndroidRuntime:E
    exit 1
  fi
  echo "App process remains alive: $1 (pid $pid)"
}
assert_running launch
adb shell settings put system accelerometer_rotation 0
adb shell settings put system user_rotation 1
sleep 3
assert_running landscape
adb shell settings put system user_rotation 0
sleep 2
assert_running portrait
if adb logcat -d -s AndroidRuntime:E | grep -q 'FATAL EXCEPTION'; then
  adb logcat -d -s AndroidRuntime:E
  exit 1
fi
echo 'Main screen survived launch and portrait/landscape rotation.'
