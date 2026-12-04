#!/bin/sh
set -eu
cargo build --locked --release --lib --target wasm32-unknown-unknown
mkdir -p public
cp "${CARGO_TARGET_DIR:-target}/wasm32-unknown-unknown/release/fluxlab.wasm" public/solver.wasm
