#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
adb root
adb wait-for-device
package=app.uralvpn.next
adb install -r delivery/app.uralvpn.ruleprobe.apk
adb install -r delivery/app.uralvpn.otherprobe.apk
adb install -r delivery/UralVPN-debug-universal.apk
adb shell pm clear "$package"
adb shell pm grant "$package" android.permission.POST_NOTIFICATIONS
adb shell appops set "$package" ACTIVATE_VPN allow
adb logcat -c
adb shell am start -W -n "$package/com.v2ray.ang.handler.RuleRouting314SmokeActivity"
for attempt in $(seq 1 60); do
  output=$(adb logcat -d -s URAL314_SMOKE:I '*:S')
  if [[ "$output" == *'FAIL '* ]]; then adb logcat -d -t 1500; exit 1; fi
  if [[ "$output" == *'READY '* ]]; then break; fi
  sleep 1
done
grep -q 'PING_PASS 314-main' <<<"$output"
grep -q 'PING_PASS 314-standard' <<<"$output"
grep -q 'READY ' <<<"$output"
sleep 5
for spec in 'app.uralvpn.ruleprobe RULE' 'app.uralvpn.otherprobe MAIN'; do
  read -r probe expected <<<"$spec"
  adb shell am start -W -n "$probe/com.uralvpn.fixture.ProbeActivity" --es expected "$expected"
  for attempt in $(seq 1 15); do
    output=$(adb logcat -d -s URAL314_PROBE:I '*:S')
    if [[ "$output" == *'FAIL '* ]]; then adb logcat -d -t 1500; exit 1; fi
    if [[ "$output" == *"PASS $probe EXIT=$expected"* ]]; then break; fi
    sleep 1
  done
  grep -q "PASS $probe EXIT=$expected" <<<"$output"
done
adb logcat -d -s URAL314_SMOKE:I URAL314_PROBE:I URAL314_EXIT:I '*:S'
echo 'PASS actual Android VPN: app uses selected exit, other app main; both native pings work.'
bash build/scripts/test315/check-fake315.sh
python3 build/scripts/test315/check-live315-diagnose.py
adb shell am force-stop "$package"
