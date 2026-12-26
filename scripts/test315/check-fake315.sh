#!/usr/bin/env bash
set -euo pipefail
for kind in fake-http fake-udp fake-udp-unconnected; do
  for spec in 'app.uralvpn.ruleprobe RULE' 'app.uralvpn.otherprobe MAIN'; do
    read -r probe expected <<<"$spec"
    adb logcat -c
    adb shell am start -W -n "$probe/com.uralvpn.fixture.ProbeActivity" --es expected "$expected" --es kind "$kind"
    for attempt in $(seq 1 15); do
      result=$(adb logcat -d -s URAL314_PROBE:I '*:S')
      if [[ "$result" == *'FAIL '* ]]; then adb logcat -d -t 1200; exit 1; fi
      if [[ "$result" == *"PASS $probe EXIT=$expected KIND=$kind"* ]]; then break; fi
      sleep 1
    done
    grep -q "PASS $probe EXIT=$expected KIND=$kind" <<<"$result"
    grep -q 'FAKE_DNS=198.' <<<"$result"
    echo "$result"
  done
done
echo 'PASS FakeDNS: HTTP, connected UDP and unconnected UDP keep per-app exits; unrelated app stays on main.'
