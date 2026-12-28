#!/usr/bin/env bash
set -euo pipefail
export BASELINE_TAG=v1.2.37
export BASELINE_VERSION_CODE=4001322
export TARGET_VERSION_CODE=4001324
bash "$GITHUB_WORKSPACE/build/scripts/check-1237-release.sh"
python3 "$GITHUB_WORKSPACE/build/scripts/test323/check-preview323.py"
# New service check settings screen should open without crashes.
adb shell am start -W -n app.uralvpn.next/com.v2ray.ang.ui.main.UralServiceCheckSettingsActivity
sleep 2
adb shell dumpsys activity activities | tr -d '\r' | grep -q 'UralServiceCheckSettingsActivity' || { echo 'Service settings screen did not open' >&2; exit 1; }
if adb logcat -d -s AndroidRuntime:E | grep -q 'FATAL EXCEPTION'; then
  adb logcat -d -s AndroidRuntime:E
  exit 1
fi
echo 'Service settings screen opened without crashes.'
