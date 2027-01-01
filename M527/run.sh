#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
os=$(uname -s)
if [ "$os" = Darwin ] && [ "$(uname -m)" != arm64 ] && [ "$(sysctl -in sysctl.proc_translated 2>/dev/null || true)" = 1 ]; then
    exec /usr/bin/arch -arm64 /bin/sh ./run.sh "$@"
fi
command -v python3 >/dev/null || { echo "Python 3 required. Install Xcode Command Line Tools."; exit 1; }
[ -r data/checksums ] || { echo "Missing M527 data folder"; exit 1; }
work=$(mktemp -d "${TMPDIR:-/tmp}/osprey-mg.XXXXXXXX")
trap 'case "$work" in */osprey-mg.????????) rm -rf "$work";; esac' EXIT
export TMPDIR="$work" BLOOD_JOBS=1
ext=so
if [ "$os" = Darwin ]; then
    ext=dylib
    mac=$(sw_vers -productVersion)
    [ "${mac%%.*}" -ge 15 ] && [ "$(uname -m)" = arm64 ] || { echo "Use macOS 15+ arm64"; exit 1; }
    xcrun --find clang >/dev/null || { echo "Install Xcode Command Line Tools"; exit 1; }
    export MACOSX_DEPLOYMENT_TARGET=15.0
fi
fail() { echo "HOLD  $*" >&2; exit 1; }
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
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -c 'import sys; assert sys.version_info>=(3,9)' || fail 'Python 3.9 or newer required'
if ! python3 -c 'import numpy' 2>/dev/null; then
    echo 'Installing NumPy in a temporary environment'
    python3 -m venv "$work/python"
    export PATH="$work/python/bin:$PATH"
    python3 -m pip install --only-binary=:all: 'numpy>=1.23,<3'
fi
echo 'Building native FP32 Blood SIMPLE'
python3 -B bindings.py "$work/kernels.$ext"
python3 -B serve.py "$work/kernels.$ext"
