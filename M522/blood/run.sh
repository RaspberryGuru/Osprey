#!/bin/sh
# Native host only. This check never runs a solver or writes solver fields.
set -eu
umask 077
export LC_ALL=C
fail() { printf '\nHOLD  %s\n' "$*" >&2; exit 1; }
[ "$#" -ge 1 ] && [ "$#" -le 2 ] || fail 'Usage: sh run.sh OUTPUT_DIR [1..6]'
out=$(cd "$1" && pwd -P)
workers=${2:-2}
case "$workers" in [1-6]) ;; *) fail 'Workers must be in 1..6.' ;; esac
cd "$(dirname "$0")"
src=$(pwd -P)
old="$src/../../M5216"
if [ ! -d "$old" ]; then old="$src/../../m5216"; fi
[ -r "$old/blood/gradient.blood" ] && [ -r "$old/bench/pool.c" ] ||
    fail 'Keep the M5216 source directory next to M522 in the same checkout.'
os=$(uname -s)
if [ "$os" = Darwin ]; then
    if [ "$(uname -m)" != arm64 ] && [ "$(sysctl -in sysctl.proc_translated 2>/dev/null || true)" = 1 ]; then
        exec /usr/bin/arch -arm64 /bin/sh "$src/run.sh" "$out" "$workers"
    fi
    [ "$(uname -m)" = arm64 ] || fail 'Run in a native Apple Silicon terminal.'
    mac=$(sw_vers -productVersion)
    [ "${mac%%.*}" -ge 15 ] || fail 'This Blood release needs macOS 15 or later.'
    xcode-select -p >/dev/null 2>&1 && xcrun --find clang >/dev/null 2>&1 &&
        xcrun --find libtool >/dev/null 2>&1 ||
        fail 'Install Xcode Command Line Tools with xcode-select --install.'
    export MACOSX_DEPLOYMENT_TARGET=15.0
    xcrun clang -arch arm64 -std=c11 -fsyntax-only -I"$old/blood" -I"$old/bench" check.c "$old/bench/pool.c" ||
        fail 'Compiler preflight failed before the Blood download.'
elif [ "$os" != Linux ]; then
    fail 'Use Apple Silicon macOS or Linux with Blood 0.0.28 on PATH.'
fi
set -- "$out"/*.bin
[ "$#" -ge 2 ] && [ "$#" -le 8 ] || fail 'Expected 2 to 8 OpenFOAM checkpoints.'
work=$(mktemp -d "${TMPDIR:-/tmp}/osprey522.XXXXXXXX")
report="$out/blood.json"
clean() {
    case "$work" in */osprey522.????????) rm -rf "$work" ;; esac
    rm -f "$report.$$.part" "$out/sensitivity.json.$$.part"
}
trap clean EXIT
trap 'exit 130' HUP INT TERM
export TMPDIR="$work" BLOOD_JOBS=1
version() { blood --version 2>/dev/null || printf 'missing'; }
case "$(version)" in
    "blood 0.0.28 "*|"blood 0.0.28") echo 'Using Blood 0.0.28 from PATH.' ;;
    *)
        [ "$os" = Darwin ] || fail 'The Linux check needs Blood 0.0.28 and Clang 19 on PATH.'
        url=https://github.com/anomalyco/blood/releases/download/v0.0.28/blood-0.0.28-macos-arm64.tar.gz
        sha=67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1
        echo 'Downloading official Blood 0.0.28 for arm64 (144 MB, temporary).'
        curl -fL --proto '=https' --proto-redir '=https' --retry 2 --connect-timeout 20 -o "$work/blood.tgz" "$url" ||
            fail 'Download failed. Use a local installation of Blood 0.0.28 or check the connection.'
        [ "$(shasum -a 256 "$work/blood.tgz" | awk '{print $1}')" = "$sha" ] ||
            fail 'Compiler checksum mismatch before extraction.'
        mkdir "$work/toolchain"
        tar -xzf "$work/blood.tgz" -C "$work/toolchain"
        export PATH="$work/toolchain:$PATH"
        case "$(version)" in "blood 0.0.28 "*|"blood 0.0.28") echo 'Compiler verified.' ;;
            *) fail 'Could not run the official Blood executable.' ;;
        esac
        ;;
esac
mkdir "$work/kernel"
cp "$old/blood/gradient.blood" package.blood norms.blood storage.blood "$work/kernel/"
echo 'Building FP64 Blood reconstruction, convection and error checks.'
(cd "$work/kernel" && blood build --release --emit staticlib -o "$work/gradient.a")
compile() {
    "$@" -std=c11 -O3 -ffp-contract=off -fno-fast-math -I"$old/blood" -I"$old/bench" \
        check.c "$old/bench/pool.c" "$work/gradient.a" -o "$work/check" -lm -pthread
}
if [ "$os" = Darwin ]; then
    compile xcrun clang -arch arm64
else
    compile cc
fi
"$work/check" "$workers" "$@" > "$report.$$.part" || fail 'Blood checkpoint validation failed.'
mv "$report.$$.part" "$report"
echo "FP64 operator validation passed. Report in $report"
if [ "${OSPREY_PRECISION_PROBE:-0}" = 1 ]; then
    echo 'Measuring FP32 input rounding sensitivity with FP64 arithmetic.'
    "$work/check" --storage "$workers" "$@" > "$out/sensitivity.json.$$.part" ||
        fail 'Storage sensitivity calculation failed.'
    mv "$out/sensitivity.json.$$.part" "$out/sensitivity.json"
    echo "Storage sensitivity report in $out/sensitivity.json"
fi
