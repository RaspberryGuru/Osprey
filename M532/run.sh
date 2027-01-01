#!/bin/sh
set -eu
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
case "${1:-}" in
    compare) shift; exec python3 -B "$here/compare532.py" "$@" ;;
esac
export OSPREY532_START="$PWD"
exec sh "$here/../M529/run.sh" calibrate532 "$@"
