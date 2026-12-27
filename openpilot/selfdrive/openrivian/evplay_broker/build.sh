#!/usr/bin/env bash
set -euo pipefail
SDK=${ANDROID_HOME:-/tmp/android-sdk}
BT=$SDK/build-tools/35.0.0
ANDROID_JAR=$SDK/platforms/android-34/android.jar
ROOT=$(cd "$(dirname "$0")" && pwd)
OUT=$ROOT/out
rm -rf "$OUT"
mkdir -p "$OUT/classes" "$OUT/dex"

"$BT/aapt2" link -o "$OUT/unsigned.apk" -I "$ANDROID_JAR" --manifest "$ROOT/app/AndroidManifest.xml" --min-sdk-version 26 --target-sdk-version 34

find "$ROOT/app/src" -name '*.java' > "$OUT/sources.txt"
javac -encoding UTF-8 --release 11 -classpath "$ANDROID_JAR" -d "$OUT/classes" @"$OUT/sources.txt"
jar cf "$OUT/classes.jar" -C "$OUT/classes" .
"$BT/d8" --min-api 26 --output "$OUT/dex" --lib "$ANDROID_JAR" "$OUT/classes.jar"
cd "$OUT/dex"
zip -q "$OUT/unsigned.apk" classes.dex
cd "$ROOT"
"$BT/zipalign" -f 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"
if [ ! -f "$ROOT/debug.keystore" ]; then
  keytool -genkeypair -keystore "$ROOT/debug.keystore" -storepass android -keypass android -alias broker -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=OpenRivian Broker" >/dev/null
fi
"$BT/apksigner" sign --ks "$ROOT/debug.keystore" --ks-pass pass:android --key-pass pass:android --out "$OUT/openrivian-broker.apk" "$OUT/aligned.apk"
echo "$OUT/openrivian-broker.apk"
