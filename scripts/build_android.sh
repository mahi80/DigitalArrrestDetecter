#!/usr/bin/env bash
# Build the Rust core for Android and generate Kotlin bindings.
# Needs: Android NDK (ANDROID_NDK_HOME), `cargo install cargo-ndk`,
#        rustup target add aarch64-linux-android armv7-linux-androideabi x86_64-linux-android
# Output: android/core/src/main/jniLibs/<abi>/libdad_core.so + Kotlin bindings
set -euo pipefail
cd "$(dirname "$0")/../core"
OUT=../android/core/src/main
cargo ndk -t arm64-v8a -t armeabi-v7a -t x86_64 -o "$OUT/jniLibs" build --release --features ffi
cargo build --features ffi   # unstripped host lib, only used to read UniFFI metadata
cargo run --features bindgen --bin uniffi-bindgen -- generate \
  --library target/debug/libdad_core.so --language kotlin --out-dir "$OUT/java"
echo "Android libs + Kotlin bindings written to $OUT"
