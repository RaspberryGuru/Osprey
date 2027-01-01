#!/bin/sh
set -eu
cd "$(dirname "$0")/bridge"
blood build --release --target wasm32-unknown-unknown --emit cdylib -o "$PWD/../bridge.wasm"
