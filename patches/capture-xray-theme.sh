#!/usr/bin/env bash
set -euo pipefail

app=app.uralvpn.next.preview2
activity=com.v2ray.ang.ui.main.MainActivity
apk=$(find xray/V2rayNG/app/build/outputs/apk/playstore/debug -name '*x86_64*.apk' -print -quit)
test -n "$apk"
adb install -g "$apk"
adb shell settings put global device_provisioned 1
adb shell settings put secure user_setup_complete 1
mkdir -p theme-screenshots

for mode in light dark; do
    adb shell am force-stop "$app"
    if [[ "$mode" == light ]]; then
        adb shell cmd uimode night no
    else
        adb shell cmd uimode night yes
    fi
    adb shell am start -W -n "$app/$activity"
    for attempt in 1 2 3 4 5; do
        adb shell uiautomator dump /sdcard/ural-window.xml >/dev/null || true
        if adb shell cat /sdcard/ural-window.xml | grep -q 'text="UralVPN Test 2"'; then break; fi
        sleep 2
    done
    adb shell cat /sdcard/ural-window.xml | grep -q 'text="UralVPN Test 2"'
    adb shell pidof "$app" >/dev/null
    adb exec-out screencap -p > "theme-screenshots/$mode.png"
done
