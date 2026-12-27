#!/usr/bin/env bash
set -euo pipefail

cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
mkdir -p baseline
curl -fsSL --retry 2 "https://github.com/$GITHUB_REPOSITORY/releases/download/v1.2.36/UralVPN-universal.apk" -o baseline/UralVPN-universal.apk
adb install baseline/UralVPN-universal.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001320 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r delivery/UralVPN-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001321 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
echo 'Android accepted test321 (4001321) as an in-place update of 1.2.36.'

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

# Open the main screens so a crash on any of them fails the build.
adb root >/dev/null 2>&1 || true
adb wait-for-device
sleep 2
open_screen() {
  local cls="$1"
  local label="$2"
  adb shell am start -W -n "$package/com.v2ray.ang.$cls" >/dev/null 2>&1 || true
  sleep 2
  assert_running "$label"
  local resumed
  resumed=$(adb shell dumpsys activity activities | tr -d '\r' | grep -m1 -E 'ResumedActivity|topResumedActivity' || true)
  echo "Resumed after $label: $resumed"
}
open_screen ui.settings.SettingsActivity settings
open_screen ui.routing.UralRoutingActivity routing
open_screen ui.main.UralServiceCheckActivity service-check
open_screen ui.logcat.LogcatActivity logs
open_screen ui.AboutActivity about
open_screen ui.checkupdate.CheckUpdateActivity check-update
if adb logcat -d -s AndroidRuntime:E | grep -q 'FATAL EXCEPTION'; then
  adb logcat -d -s AndroidRuntime:E
  exit 1
fi
echo 'Main screens opened without crashes.'
