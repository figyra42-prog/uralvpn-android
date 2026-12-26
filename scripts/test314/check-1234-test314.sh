#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
mkdir -p baseline
gh api -H 'Accept: application/vnd.github+json' "repos/$GITHUB_REPOSITORY/actions/artifacts/17871440892/zip" > baseline/test312.zip
echo '52f653ae81c5c35a9178e7117e8294678e0af9752eff3814e76a6463c6c13b11  baseline/test312.zip' | sha256sum -c -
unzip -j baseline/test312.zip UralVPN-universal.apk -d baseline
adb install baseline/UralVPN-universal.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001312 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r delivery/UralVPN-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001314 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
echo 'Android accepted test314 as an in-place update of test312.'
adb shell pm grant "$package" android.permission.POST_NOTIFICATIONS || true
adb logcat -c
adb shell am start -W -n "$package/com.v2ray.ang.ui.main.MainActivity"
sleep 3
adb shell pidof "$package"
python3 build/scripts/test313/check-ui313.py
if adb logcat -d -s AndroidRuntime:E | grep -q 'FATAL EXCEPTION'; then
  adb logcat -d -s AndroidRuntime:E
  exit 1
fi

python3 build/scripts/test314/check-dns314.py

bash build/scripts/test313/check-native313.sh

bash build/scripts/test314/check-native314.sh
