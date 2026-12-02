#!/usr/bin/env bash
# Regenerate the checked-in Kotlin + Swift bindings in bindings/ (any OS).
set -euo pipefail
cd "$(dirname "$0")/../core"
cargo build --features ffi
LIB=target/debug/libdad_core.so; [[ "$(uname)" == "Darwin" ]] && LIB=target/debug/libdad_core.dylib
for lang in kotlin swift; do
  cargo run --features bindgen --bin uniffi-bindgen -- generate --library "$LIB" --language "$lang" --out-dir "../bindings/$lang"
done
