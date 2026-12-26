#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
# Internal settings activities are intentionally not exported. The emulator
# test needs root shell, as in the original UI suite; production stays unchanged.
for attempt in $(seq 1 10); do
  adb wait-for-device
  adb root || true
  adb wait-for-device
  if test "$(adb shell id -u | tr -d '\r')" = 0; then break; fi
  sleep 1
done
test "$(adb shell id -u | tr -d '\r')" = 0
adb shell wm size 720x1600
adb shell wm density 320
adb install -r delivery/UralVPN-universal.apk
python3 build/scripts/test314/check-dns314.py
