#!/usr/bin/env bash
set -euo pipefail
root="$RUNNER_TEMP/routing314-probes"
mkdir -p "$root/classes" "$root/dex"
sdk="$ANDROID_HOME/platforms/android-37.0/android.jar"
btools="$ANDROID_HOME/build-tools/37.0.0"
javac -source 8 -target 8 -classpath "$sdk" -d "$root/classes" build/scripts/test314/ProbeActivity.java
find "$root/classes" -name '*.class' -print0 | xargs -0 "$btools/d8" --lib "$sdk" --output "$root/dex"
keytool -genkeypair -keystore "$root/debug.keystore" -storepass android -keypass android -alias androiddebugkey -dname CN=Fixture -keyalg RSA -validity 30
for package in app.uralvpn.ruleprobe app.uralvpn.otherprobe; do
  cat > "$root/AndroidManifest.xml" <<XML
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="$package"><uses-sdk android:minSdkVersion="24" android:targetSdkVersion="35"/><uses-permission android:name="android.permission.INTERNET"/><application android:label="Routing fixture" android:usesCleartextTraffic="true"><activity android:name="com.uralvpn.fixture.ProbeActivity" android:exported="true"/></application></manifest>
XML
  "$btools/aapt2" link -I "$sdk" --manifest "$root/AndroidManifest.xml" -o "$root/$package.apk"
  zip -qj "$root/$package.apk" "$root/dex/classes.dex"
  "$btools/apksigner" sign --ks "$root/debug.keystore" --ks-pass pass:android --key-pass pass:android "$root/$package.apk"
  cp "$root/$package.apk" delivery/
done
