#!/usr/bin/env bash
set -euo pipefail

app=app.uralvpn.next.preview
activity=com.v2ray.ang.ui.main.MainActivity
apk=$(find xray/V2rayNG/app/build/outputs/apk/playstore/debug -name '*x86_64*.apk' -print -quit)
test -n "$apk"
adb install -g "$apk"
mkdir -p theme-screenshots

for mode in light dark; do
    adb shell am force-stop "$app"
    if [[ "$mode" == light ]]; then
        adb shell cmd uimode night no
    else
        adb shell cmd uimode night yes
    fi
    adb shell am start -W -n "$app/$activity"
    sleep 3
    adb shell pidof "$app" >/dev/null
    adb exec-out screencap -p > "theme-screenshots/$mode.png"
done
