#!/bin/bash
set -euo pipefail

ROOT="${FIRE_TV_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}/apps/dnsshield"
SDK="${ANDROID_HOME:-/opt/homebrew/share/android-commandlinetools}"
BT="$SDK/build-tools/35.0.0"
JAVA_HOME="/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home"
AJAR="$SDK/platforms/android-25/android.jar"
OUT="$ROOT/build"
export JAVA_HOME
export PATH="$JAVA_HOME/bin:$PATH"

rm -rf "$OUT/classes" "$OUT/dex" "$OUT/res.zip" "$OUT/base.apk" "$OUT/aligned.apk" "$OUT/dns-shield.apk" "$OUT/unsigned.apk"
mkdir -p "$OUT/classes" "$OUT/dex"

python3 "$ROOT/gen_assets.py"

echo "== aapt2 compile/link"
"$BT/aapt2" compile --dir "$ROOT/res" -o "$OUT/res.zip"
"$BT/aapt2" link -o "$OUT/base.apk" -I "$AJAR" \
  --manifest "$ROOT/AndroidManifest.xml" \
  --min-sdk-version 25 --target-sdk-version 25 \
  --version-code 1 --version-name 1.0.0 \
  "$OUT/res.zip"

echo "== javac"
"$JAVA_HOME/bin/javac" -source 8 -target 8 -encoding UTF-8 -Xlint:-options \
  -classpath "$AJAR" \
  -d "$OUT/classes" \
  $(find "$ROOT/src" -name '*.java')

echo "== d8"
"$BT/d8" --min-api 25 --lib "$AJAR" --output "$OUT/dex" \
  $(find "$OUT/classes" -name '*.class')

echo "== package"
( cd "$OUT/dex" && zip -q "$OUT/base.apk" classes.dex )
"$BT/zipalign" -f 4 "$OUT/base.apk" "$OUT/unsigned.apk"
"$BT/apksigner" sign \
  --ks "$HOME/.android/debug.keystore" --ks-pass pass:android --key-pass pass:android \
  --v1-signing-enabled true --v2-signing-enabled true --min-sdk-version 25 \
  --out "$OUT/dns-shield.apk" "$OUT/unsigned.apk"
"$BT/apksigner" verify --verbose "$OUT/dns-shield.apk" | head -6
ls -la "$OUT/dns-shield.apk"
md5 "$OUT/dns-shield.apk"
