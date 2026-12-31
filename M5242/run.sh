#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
if [ "$(uname -s)" = Darwin ] && [ "$(uname -m)" != arm64 ] && [ "$(sysctl -in sysctl.proc_translated 2>/dev/null || true)" = 1 ]; then
    exec /usr/bin/arch -arm64 /bin/sh ./run.sh "$@"
fi
command -v python3 >/dev/null || { echo "Python 3 required. Install Xcode Command Line Tools."; exit 1; }
[ -r G025.bin ] || [ -r data/G025.00.gz ] || { echo "Missing G025 input. Check out the entire M5242 directory."; exit 1; }
case "${1:-native}" in
    web) exec python3 -B serve.py ;;
    native) ;;
    *) echo "Use sh run.sh or sh run.sh web"; exit 1 ;;
esac
work=$(mktemp -d "${TMPDIR:-/tmp}/osprey-pt.XXXXXXXX")
trap 'case "$work" in */osprey-pt.????????) rm -rf "$work";; esac' EXIT
export TMPDIR="$work" BLOOD_JOBS=1
ext=so
if [ "$(uname -s)" = Darwin ]; then
    ext=dylib
    mac=$(sw_vers -productVersion)
    [ "${mac%%.*}" -ge 15 ] && [ "$(uname -m)" = arm64 ] || { echo "Use macOS 15+ arm64 or sh run.sh web"; exit 1; }
    xcrun --find clang >/dev/null || { echo "Install Xcode Command Line Tools or use sh run.sh web"; exit 1; }
    export MACOSX_DEPLOYMENT_TARGET=15.0
fi
fail() { echo "HOLD  $*  Browser-only fallback available via sh run.sh web" >&2; exit 1; }
version() { blood --version 2>/dev/null || printf 'missing'; }
case "$(version)" in
    "blood 0.0.28 "*|"blood 0.0.28") echo 'Using Blood 0.0.28 from PATH.' ;;
    *)
        [ "$os" = Darwin ] || fail 'Linux needs Blood 0.0.28 and Clang 19 on PATH.'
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
mkdir "$work/math"
cp bridge/math.blood "$work/math/"
echo 'Package { name: "bridge", version: "0.1.0", ffi: Ffi { symbols: ["pt_triad","pt_sum","pt_dot","pt_grad","pt_apply","pt_pcg"] } }' > "$work/math/package.blood"
(cd "$work/math" && blood build --release --emit cdylib -o "$work/kernels.$ext")
python3 -B serve.py "$work/kernels.$ext"
