#!/usr/bin/env bash
set -euo pipefail
export BASELINE_TAG=v1.2.37
export BASELINE_VERSION_CODE=4001322
export TARGET_VERSION_CODE=4001324
bash "$GITHUB_WORKSPACE/build/scripts/check-1237-release.sh"
python3 "$GITHUB_WORKSPACE/build/scripts/test323/check-preview323.py"
# New service check settings screen should open without crashes.
output=$(adb shell am start -W -n app.uralvpn.next/com.v2ray.ang.ui.main.UralServiceCheckSettingsActivity 2>&1 || true)
if [[ "$output" != *"Status: ok"* ]]; then
  echo "$output" >&2
  exit 1
fi
resumed=false
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  sleep 0.5
  dump=$(adb shell dumpsys activity activities | tr -d '\r' || true)
  if [[ "$dump" == *UralServiceCheckSettingsActivity* ]]; then
    resumed=true
    break
  fi
done
if [[ "$resumed" != true ]]; then
  echo 'Service settings screen did not open' >&2
  exit 1
fi
crash=$(adb logcat -d -s AndroidRuntime:E | tr -d '\r' || true)
if [[ "$crash" == *'FATAL EXCEPTION'* ]]; then
  echo "$crash" >&2
  exit 1
fi
echo 'Service settings screen opened without crashes.'
