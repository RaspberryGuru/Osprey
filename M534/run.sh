#!/bin/sh
set -eu
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
export OSPREY534_START="$PWD"
exec sh "$here/../M529/run.sh" generation534 "$@"
