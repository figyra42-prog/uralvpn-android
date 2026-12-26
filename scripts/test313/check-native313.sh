#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
debug_apk=$(find xray/V2rayNG/app/build/outputs/apk/playstore/debug -name '*universal*.apk' -print -quit)
test -n "$debug_apk"
adb install -r "$debug_apk"
adb shell pm clear "$package"
adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity"
sleep 3
run_phase() {
  local marker="$1"
  shift
  adb logcat -c
  adb shell am start -W -n "$package/com.v2ray.ang.handler.RuleBinding313SmokeActivity" "$@"
  for attempt in $(seq 1 30); do
    output=$(adb logcat -d -s URAL313_SMOKE:I '*:S')
    if [[ "$output" == *'FAIL '* ]]; then
      echo "$output"
      exit 1
    fi
    if [[ "$output" == *"$marker"* ]]; then
      echo "$output"
      return 0
    fi
    sleep 1
  done
  adb logcat -d -s URAL313_SMOKE:I AndroidRuntime:E '*:S'
  exit 1
}
run_phase PHASE1_PASS
adb shell am force-stop "$package"
run_phase 'PASS subscription replacement' --ez restore true
