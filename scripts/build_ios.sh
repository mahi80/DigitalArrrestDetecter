#!/usr/bin/env bash
# Build the Rust core as an XCFramework for iOS and generate Swift bindings. Run on macOS.
# Needs: Xcode, rustup target add aarch64-apple-ios aarch64-apple-ios-sim x86_64-apple-ios
set -euo pipefail
cd "$(dirname "$0")/../core"
for t in aarch64-apple-ios aarch64-apple-ios-sim x86_64-apple-ios; do
  cargo build --release --features ffi --target "$t"
done
mkdir -p target/sim-universal
lipo -create target/aarch64-apple-ios-sim/release/libdad_core.a target/x86_64-apple-ios/release/libdad_core.a \
     -output target/sim-universal/libdad_core.a
cargo build --features ffi
cargo run --features bindgen --bin uniffi-bindgen -- generate \
  --library target/debug/libdad_core.dylib --language swift --out-dir ../bindings/swift
HDRS=$(mktemp -d); cp ../bindings/swift/dad_coreFFI.h "$HDRS/"; cp ../bindings/swift/dad_coreFFI.modulemap "$HDRS/module.modulemap"
rm -rf ../ios/DadCore.xcframework
xcodebuild -create-xcframework \
  -library target/aarch64-apple-ios/release/libdad_core.a -headers "$HDRS" \
  -library target/sim-universal/libdad_core.a -headers "$HDRS" \
  -output ../ios/DadCore.xcframework
cp ../bindings/swift/dad_core.swift ../ios/
echo "ios/DadCore.xcframework + ios/dad_core.swift ready"
