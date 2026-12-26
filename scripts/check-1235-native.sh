#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
mkdir -p xray/V2rayNG/app/build/outputs/apk/playstore/debug
cp delivery/UralVPN-debug-universal.apk xray/V2rayNG/app/build/outputs/apk/playstore/debug/verified317-universal.apk
adb root
adb wait-for-device
bash build/scripts/test313/check-native313.sh
bash build/scripts/test315/check-ready315.sh
