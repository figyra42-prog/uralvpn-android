#!/usr/bin/env bash
set -euo pipefail

cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
baseline_tag=${BASELINE_TAG:-v1.2.36}
baseline_code=${BASELINE_VERSION_CODE:-4001320}
target_code=${TARGET_VERSION_CODE:-4001322}
mkdir -p baseline
curl -fsSL --retry 2 "https://github.com/$GITHUB_REPOSITORY/releases/download/$baseline_tag/UralVPN-universal.apk" -o baseline/UralVPN-universal.apk
adb install baseline/UralVPN-universal.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq "versionCode=$baseline_code " <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r delivery/UralVPN-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq "versionCode=$target_code " <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
echo "Android accepted $target_code as an in-place update of $baseline_code."

adb shell pm grant "$package" android.permission.POST_NOTIFICATIONS || true
adb logcat -c
main_component="$package/com.v2ray.ang.ui.main.MainActivity"
assert_running() {
  local pid
  pid=$(adb shell pidof "$package" | tr -d '\r')
  [[ -n "$pid" ]] || { printf 'Process missing after %s\n' "$1" >&2; exit 1; }
}
assert_resumed() {
  local component="$1" label="$2" dump line top resumed i
  for ((i=0; i<10; ++i)); do
    dump=$(adb shell dumpsys activity activities | tr -d '\r')
    top='' resumed=''
    while IFS= read -r line; do
      case "$line" in
        *topResumedActivity:*|*mTopResumedActivity=*) top="$line"; break ;;
        *mResumedActivity:*|*mResumedActivity=*|*ResumedActivity:*) resumed=${resumed:-$line} ;;
      esac
    done <<<"$dump"
    resumed=${top:-$resumed}
    if [[ " $resumed " == *" $component "* ]]; then
      printf 'Resumed %s: %s\n' "$label" "$component"
      return 0
    fi
    sleep 0.5
  done
  printf 'Expected %s (%s), got %s\n' "$label" "$component" "${resumed:-none}" >&2
  exit 1
}
assert_healthy() {
  local log
  assert_running "$2"
  assert_resumed "$1" "$2"
  log=$(adb logcat -d -s AndroidRuntime:E)
  if [[ "$log" == *'FATAL EXCEPTION'* ]]; then
    printf 'Fatal exception at %s\n' "$2" >&2
    exit 1
  fi
}
open_screen() {
  local component="$package/com.v2ray.ang.$1" label="$2" output
  if ! output=$(adb shell am start -W -n "$component" 2>&1) ||
     ! grep -Eq '^Status:[[:space:]]+ok[[:space:]]*$' <<<"$output" ||
     grep -Eq 'Error:|Error type|SecurityException|Permission Denial|Exception occurred' <<<"$output"; then
    printf 'Launch failed: %s\n%s\n' "$component" "$output" >&2
    exit 1
  fi
  sleep 2
  assert_healthy "$component" "$label"
}
open_screen ui.main.MainActivity launch
adb shell settings put system accelerometer_rotation 0
adb shell settings put system user_rotation 1
sleep 3
assert_healthy "$main_component" landscape
adb shell settings put system user_rotation 0
sleep 2
assert_healthy "$main_component" portrait

# Internal Activities are not exported; use only a root-capable CI emulator.
# Restarting adbd may close the root command's transport before it replies.
# Only the subsequent UID check determines whether root is really available.
adb root || true
adb wait-for-device
root_ready=false
for ((attempt=0; attempt<10; ++attempt)); do
  if [[ $(adb shell id -u 2>/dev/null | tr -d '\r') == 0 ]]; then
    root_ready=true
    break
  fi
  sleep 0.5
done
[[ $root_ready == true ]] || { echo 'CI emulator did not become root' >&2; exit 1; }
open_screen ui.settings.SettingsActivity settings
open_screen ui.routing.UralRoutingActivity routing
open_screen ui.main.UralServiceCheckActivity service-check
open_screen ui.logcat.LogcatActivity logs
open_screen ui.AboutActivity about
open_screen ui.checkupdate.CheckUpdateActivity check-update

echo 'All tested screens resumed without crashes.'

