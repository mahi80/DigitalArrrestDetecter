#!/usr/bin/env bash
# Build the Rust core for Android and the APK.
# Needs: Android SDK + NDK (ANDROID_NDK_HOME), Gradle 8.11+, `cargo install cargo-ndk`,
#        rustup target add aarch64-linux-android armv7-linux-androideabi x86_64-linux-android
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/core"
cargo ndk -t arm64-v8a -t armeabi-v7a -t x86_64 -o "$ROOT/android/app/src/main/jniLibs" build --release --features ffi
"$ROOT/scripts/build_bindings.sh"     # Kotlin bindings live in bindings/kotlin (used directly by Gradle)
cd "$ROOT/android"
gradle assembleDebug
echo "APK: $ROOT/android/app/build/outputs/apk/debug/app-debug.apk"
