#!/usr/bin/env bash
set -euo pipefail
cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
# Verify an in-place update from the exact phone-tested test315, then
# exercise the public-version upgrade and UI on a clean baseline.
mkdir -p baseline315
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/17902831350/zip" > baseline315/test315.zip
echo 'd9aeec4a4b660e739671c3c9303f75465f28412031fa78321efcc45a56cea8e1  baseline315/test315.zip' | sha256sum -c -
unzip -j baseline315/test315.zip UralVPN-universal.apk -d baseline315
adb install baseline315/UralVPN-universal.apk
old_install=$(adb shell dumpsys package "$package" | sed -n 's/^ *firstInstallTime=//p' | head -1 | tr -d '\r')
test -n "$old_install"
adb install -r delivery/UralVPN-universal.apk
adb shell dumpsys package "$package" > baseline315/after.txt
grep -Fq 'versionCode=4001317 ' baseline315/after.txt
grep -Fq "firstInstallTime=$old_install" baseline315/after.txt
echo 'Android accepted 1.2.35 over phone-tested test315 without reinstall.'
adb uninstall "$package"
mkdir -p baseline
gh release download v1.2.34 -R "$GITHUB_REPOSITORY" -p UralVPN-universal.apk -D baseline
adb install baseline/UralVPN-universal.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001302 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r delivery/UralVPN-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001317 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
echo 'Android accepted 1.2.35 as an in-place update of public 1.2.34.'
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

python3 build/scripts/check-app-locations-menu.py

python3 build/scripts/test314/check-dns314.py

bash build/scripts/test313/check-native313.sh

bash build/scripts/test315/check-ready315.sh
