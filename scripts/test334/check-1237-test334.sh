#!/usr/bin/env bash
set -euo pipefail
export BASELINE_TAG=v1.2.37
export BASELINE_VERSION_CODE=4001322
export TARGET_VERSION_CODE=4001334
bash "$GITHUB_WORKSPACE/build/scripts/check-1237-release.sh"
python3 "$GITHUB_WORKSPACE/build/scripts/test323/check-preview323.py"
check_screen() {
  local activity="$1" label="$2" output resumed=false attempt dump crash
  output=$(adb shell am start -W -n "app.uralvpn.next/$activity" 2>&1 || true)
  if [[ "$output" != *"Status: ok"* ]]; then
    echo "$output" >&2
    exit 1
  fi
  for attempt in 1 2 3 4 5 6 7 8 9 10; do
    sleep 0.5
    dump=$(adb shell dumpsys activity activities | tr -d '\r' || true)
    if [[ "$dump" == *"$activity"* ]]; then
      resumed=true
      break
    fi
  done
  if [[ "$resumed" != true ]]; then
    echo "$label opened on screen? no" >&2
    exit 1
  fi
  crash=$(adb logcat -d -s AndroidRuntime:E | tr -d '\r' || true)
  if [[ "$crash" == *'FATAL EXCEPTION'* ]]; then
    echo "$crash" >&2
    exit 1
  fi
  echo "$label opened without crashes."
}
check_screen "com.v2ray.ang.ui.main.UralServiceCheckSettingsActivity" "Service settings"
check_screen "com.v2ray.ang.ui.main.UralChainEntryActivity" "Entry picker"
check_screen "com.v2ray.ang.ui.main.UralServerConfigActivity" "Server configuration"
