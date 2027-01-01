#!/bin/sh
set -eu
cd "$(dirname "$0")"
case "${1:-}" in
    compare) shift; exec python3 -B report531.py "$@" ;;
    --help|-h) cat README.md; exit 0 ;;
esac
export OSPREY531_DIR="$PWD"
exec sh ../M529/run.sh calibrate531 "$@"
