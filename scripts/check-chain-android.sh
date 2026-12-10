#!/usr/bin/env bash
set -euo pipefail
log="$RUNNER_TEMP/chain-fixtures.log"
python "$GITHUB_WORKSPACE/build/scripts/chain-test-fixture.py" > "$log" 2>&1 &
fixture_pid=$!
trap 'kill "$fixture_pid" 2>/dev/null || true; cat "$log"; timeout 15 adb shell dumpsys connectivity | grep -F "Transports: VPN" || true; timeout 15 adb logcat -d -s AndroidRuntime ChainProbe ActivityManager || true' EXIT
for _ in {1..30}; do
    if grep -q 'fixtures ready' "$log"; then break; fi
    kill -0 "$fixture_pid"
    sleep 1
done
grep -q 'fixtures ready' "$log"

cd "$GITHUB_WORKSPACE/xray/V2rayNG"
timeout 260 ./gradlew :app:assemblePlaystoreDebug :app:assemblePlaystoreDebugAndroidTest -PABI_FILTERS=x86_64
adb install -r -g "$(find app/build/outputs/apk/playstore/debug -name '*x86_64*.apk' -print -quit)"
adb install -r "$(find app/build/outputs/apk/androidTest/playstore/debug -name '*.apk' -print -quit)"
adb shell cmd appops set app.uralvpn.next.chaintest ACTIVATE_VPN allow
timeout -k 10 120 adb shell am instrument -w -r -e class com.v2ray.ang.ui.server.ProxyChainEditorTest     app.uralvpn.next.chaintest.test/androidx.test.runner.AndroidJUnitRunner | tee "$RUNNER_TEMP/chain-instrumentation.log"
grep -q '^OK (1 test)' "$RUNNER_TEMP/chain-instrumentation.log"
grep -q 'entry connected to 10.0.2.2:19082' "$log"
grep -q 'exit connected to 10.0.2.2:19083' "$log"
grep -q 'page received /uralvpn-e2e' "$log"

grep -q 'page received /uralvpn-direct' "$log"
grep -q 'entry intentionally unavailable' "$log"
grep -q 'exit intentionally unavailable' "$log"
grep -q 'page received /uralvpn-restored' "$log"
if grep -E 'page received /uralvpn-(entry|exit)-down' "$log"; then
    exit 1
fi
