#!/bin/sh
set -eu
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
export OSPREY535_START="$PWD"
local_mesh=no
for flag do
    case "$flag" in --local-mesh|--help|-h) local_mesh=yes;; esac
done
if [ "$(uname -s)" = Darwin ] && [ -z "${OSPREY535_AWAKE:-}" ]; then
    export OSPREY535_AWAKE=1
    exec /usr/bin/caffeinate -i /bin/sh "$here/run.sh" "$@"
fi
if [ "$local_mesh" = no ]; then
    docker info >/dev/null 2>&1 || { echo 'Start Docker Desktop to build the OpenFOAM mesh worker.' >&2; exit 1; }
    docker build --build-arg RUN_UID="$(id -u)" -t osprey-m535:local "$here/mesh"
fi
exec sh "$here/../M529/run.sh" campaign535 "$@"
