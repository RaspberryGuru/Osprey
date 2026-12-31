#!/bin/sh
# Native Apple Silicon Blood host and an isolated v1912 CPU container.
set -eu
umask 077
fail() { printf 'HOLD  %s\n' "$*" >&2; exit 1; }
mode=${1:-quick}
case "$mode" in smoke|quick|pair|full) ;; *) fail 'Usage: sh M522/run.sh [smoke|quick|pair|full] [report-directory]' ;; esac
[ "$#" -le 2 ] || fail 'Supply a single optional report directory.'
here=$(cd "$(dirname "$0")" && pwd -P)
dir=${2:-"$HOME/Osprey-M522/$(date -u +%Y%m%dT%H%M%SZ)-$$"}
mkdir -p "$dir"
out=$(cd "$dir" && pwd -P)
[ "$out" != / ] && [ "$out" != "$HOME" ] || fail 'Use a dedicated report directory.'
case "$out" in "$here"|"$here"/*|*,*) fail 'Use a report folder outside M522 without commas.' ;; esac
if [ ! -f "$out/manifest.json" ] && [ -n "$(ls -A "$out")" ]; then
    fail 'Use an empty directory or a saved M5.22 report.'
fi
printf 'M5.22 · %s · %s\n' "$mode" "$out"
workers=${BLOOD_WORKERS:-2}
case "$workers" in [1-6]) ;; *) fail 'BLOOD_WORKERS must be in 1..6.' ;; esac
image=${OSPREY_IMAGE:-osprey-m5201:local}
if [ "${OSPREY_LOCAL:-0}" = 1 ]; then
    [ "$(uname -s)" = Linux ] || fail 'The direct engine path needs Linux v1912.'
    run() { python -u "$here/driver.py" "$1" "$mode" "$out"; }
else
    command -v docker >/dev/null || fail 'Docker CLI missing. Start Docker Desktop.'
    docker info >/dev/null || fail 'Start Docker Desktop and try again.'
    if ! docker image inspect "$image" >/dev/null 2>&1; then
        [ -z "${OSPREY_IMAGE:-}" ] || fail "Image not found: $image"
        image=osprey-m522:local
        if ! docker image inspect "$image" >/dev/null 2>&1; then
            echo "Building the isolated M5.22 CPU runtime from source."
            docker build -t "$image" "$here/runtime"
        fi
    fi
    id=$(docker image inspect -f '{{.Id}}' "$image")
    arch=$(docker image inspect -f '{{.Architecture}}' "$id")
    if [ "$(uname -s)" = Darwin ]; then
        [ "$arch" = arm64 ] || fail 'Use the native Linux arm64 M5.20.1 image on Apple Silicon.'
        xcode-select -p >/dev/null 2>&1 || fail 'Install Xcode Command Line Tools.'
    fi
    run() {
        docker run --rm --init --network none --user "$(id -u):$(id -g)" \
          -e HOME=/tmp -e USER=osprey -e LOGNAME=osprey -e OSPREY_IMAGE_ID="$id" \
          --mount "type=bind,src=$here,dst=/benchmark,readonly" \
          --mount "type=bind,src=$out,dst=/report" \
          --entrypoint python "$id" -u /benchmark/driver.py "$1" "$mode" /report
    }
fi
d="$out/preflight"
if [ ! -f "$d/prepared.json" ]; then
    run prepare
fi
if [ ! -f "$d/gate.json" ]; then
    sh "$here/blood/run.sh" "$d/blood" "$workers"
fi
run measure
case "$mode" in smoke|quick) file=checks.json ;; *) file=report.json ;; esac
printf 'Results · %s/%s\n' "$out" "$file"
