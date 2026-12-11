#!/usr/bin/env bash
set -euo pipefail

cd "$GITHUB_WORKSPACE"
package=app.uralvpn.next
gh release download v1.2.12 -R "$GITHUB_REPOSITORY" -p UralVPN-universal.apk -D baseline
adb install baseline/UralVPN-universal.apk
before=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001177 ' <<<"$before"
install_time=$(sed -n 's/^ *firstInstallTime=//p' <<<"$before" | head -1)
test -n "$install_time"
adb install -r delivery/UralVPN-universal.apk
after=$(adb shell dumpsys package "$package" | tr -d '\r')
grep -Fq 'versionCode=4001187 ' <<<"$after"
grep -Fq "firstInstallTime=$install_time" <<<"$after"
echo 'Android accepted 1.2.13 as an in-place update of 1.2.12.'
