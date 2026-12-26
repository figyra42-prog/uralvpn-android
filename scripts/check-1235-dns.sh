#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
adb wait-for-device
adb shell wm size 720x1600
adb shell wm density 320
adb install -r delivery/UralVPN-universal.apk
python3 build/scripts/test314/check-dns314.py
