#!/bin/sh
# Osprey M5.21.6. All build products live in a private temporary directory.
set -eu
umask 077
export LC_ALL=C
mode=${1:-quick}
usage() { echo 'Usage: sh run.sh [quick|full] [1..6]' >&2; exit 2; }
[ "$#" -le 2 ] || usage
case "$mode" in quick) cap=${2:-2} ;; full) cap=${2:-6} ;; *) usage ;; esac
case "$cap" in [1-6]) ;; *) usage ;; esac
cd "$(dirname "$0")"
src=$(pwd -P)
sources="bench/main.c bench/pool.c bench/kernel.c bench/mesh.c bench/check.c bench/schedule.c"
fail() { printf '\nHOLD  %s\n' "$*" >&2; exit 1; }
os=$(uname -s)
if [ "$os" = Darwin ]; then
    if [ "$(uname -m)" != arm64 ] && [ "$(sysctl -in sysctl.proc_translated 2>/dev/null || true)" = 1 ]; then
        exec /usr/bin/arch -arm64 /bin/sh "$src/run.sh" "$mode" "$cap"
    fi
    [ "$(uname -m)" = arm64 ] || fail 'Run in a native Apple Silicon terminal.'
    mac=$(sw_vers -productVersion)
    [ "${mac%%.*}" -ge 15 ] || fail 'This Blood release needs macOS 15 or later.'
    xcode-select -p >/dev/null 2>&1 && xcrun --find clang >/dev/null 2>&1 &&
        xcrun --find libtool >/dev/null 2>&1 ||
        fail 'Install Xcode Command Line Tools with xcode-select --install and run this again.'
    export MACOSX_DEPLOYMENT_TARGET=15.0
    printf 'Native Apple Silicon  /  macOS %s\n' "$mac"
    echo 'Checking the benchmark against the installed macOS SDK.'
    xcrun clang -arch arm64 -std=c11 -fsyntax-only $sources ||
        fail 'Mac compiler preflight failed before the Blood download.'
elif [ "$os" != Linux ]; then
    fail 'Use Apple Silicon macOS or the Linux development toolchain.'
fi
command -v shasum >/dev/null || fail 'Missing shasum.'
check_sha() { actual=$(shasum -a 256 "$1" | awk '{print $1}'); [ "$actual" = "$2" ]; }
work=$(mktemp -d "${TMPDIR:-/tmp}/osprey5216.XXXXXXXX")
cleanup_osprey5216() { case "$work" in */osprey5216.????????) rm -rf "$work" ;; esac; }
trap cleanup_osprey5216 EXIT
trap 'exit 130' HUP INT TERM
export TMPDIR="$work"
export BLOOD_JOBS=1

# A Git checkout carries one split gzip stream. The original download used a
# single raw file. Validate the same uncompressed bytes in both distributions.
fixture="$src/g025.bin"
if [ -d "$src/data" ]; then
    command -v gzip >/dev/null || fail 'Missing gzip.'
    fixture="$work/g025.bin"
    set -- "$src"/data/g025.gz.[0-9][0-9][0-9]
    [ "$#" -eq 18 ] || fail 'Expected 18 G025 parts in M5216/data. Check your checkout.'
    echo 'Preparing the connected G025 mesh in temporary storage.'
    cat "$@" | gzip -dc > "$fixture" || fail 'Could not decompress G025. Check the data parts.'
fi
[ -f "$fixture" ] && check_sha "$fixture" cb95736aaeba7bd0bddd77bfcdae0523f6176c4651b03fe94ce74646d29a4a93 ||
    fail 'G025 input missing or corrupt. Check the files in M5216/data.'
echo 'G025 checksum verified.'
version() { blood --version 2>/dev/null || printf 'missing'; }
case "$(version)" in
    "blood 0.0.28 "*|"blood 0.0.28") echo 'Using Blood 0.0.28 from PATH.' ;;
    *)
        [ "$os" = Darwin ] || fail 'The Linux verification path needs Blood 0.0.28 and Clang 19 in PATH.'
        url=https://github.com/anomalyco/blood/releases/download/v0.0.28/blood-0.0.28-macos-arm64.tar.gz
        sha=67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1
        echo 'Downloading official Blood 0.0.28 for arm64 (144 MB, temporary).'
        curl -fL --proto '=https' --proto-redir '=https' --retry 2 --connect-timeout 20 -o "$work/blood.tgz" "$url" ||
            fail 'Compiler download failed. Check the Internet connection or use Blood 0.0.28 on PATH.'
        check_sha "$work/blood.tgz" "$sha" || fail 'Compiler checksum mismatch. Stopping before extraction.'
        mkdir "$work/toolchain"
        tar -xzf "$work/blood.tgz" -C "$work/toolchain"
        export PATH="$work/toolchain:$PATH"
        case "$(version)" in "blood 0.0.28 "*|"blood 0.0.28") echo 'Compiler verified.' ;;
            *) fail 'Could not run the official Blood executable. Run blood --version to check a local installation.' ;;
        esac
        ;;
esac
mkdir "$work/kernel"
cp blood/gradient.blood blood/package.blood "$work/kernel/"
echo 'Building native FP64 Blood kernels. This can take a moment.'
(cd "$work/kernel" && blood build --release --emit staticlib -o "$work/gradient.a")
set -- -std=c11 -O3 -ffp-contract=off -fno-fast-math $sources "$work/gradient.a" -o "$work/osprey5216"
if [ "$os" = Darwin ]; then
    xcrun clang -arch arm64 "$@" -lm
else
    cc "$@" -lm -pthread -ldl
fi
report="$src/Osprey-M5216-$(date -u +%Y%m%dT%H%M%SZ)-$$.json"
printf 'Osprey M5.21.6 | %s | up to %s CPU workers | FP64 | no Docker access\n' "$mode" "$cap"
"$work/osprey5216" "$mode" "$cap" "$fixture" "$report"
printf '\nResults saved here\n%s\nOpen report.html locally and drop the JSON into it.\n' "$report"
