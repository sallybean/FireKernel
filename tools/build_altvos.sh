#!/bin/zsh
# Builds refs/altVOS debug APK. Always exits 0 because of the trailing echo; check the output for BUILD_RC=0.
ROOT="${FIRE_TV_ROOT:-${0:A:h:h}}"
export JAVA_HOME="${JAVA_HOME:-/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home}"
export ANDROID_HOME="${ANDROID_HOME:-/opt/homebrew/share/android-commandlinetools}"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
export PATH="$HOME/.cargo/bin:$ROOT/tools/gradle-8.11.1/bin:$ROOT/tools/ninja:$JAVA_HOME/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
cd "$ROOT/refs/altVOS" || { echo "BUILD_RC=missing-refs-altVOS"; exit 0; }
gradle --no-daemon --console=plain assembleDebug
echo "BUILD_RC=$?"
