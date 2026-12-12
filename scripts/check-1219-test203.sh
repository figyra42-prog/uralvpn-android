#!/usr/bin/env bash
set -euo pipefail

cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
mkdir -p baseline
curl -fsSL --retry 2 "https://github.com/$GITHUB_REPOSITORY/releases/download/v1.2.17/UralVPN-universal.apk" -o baseline/UralVPN-universal.apk
adb install baseline/UralVPN-universal.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001197 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r delivery/UralVPN-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001203 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
echo 'Android accepted the 1.2.17 test build with the subscription routing auto-import as an in-place update of 1.2.17.'
