#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
os=$(uname -s)
if [ "$os" = Darwin ] && [ "$(uname -m)" != arm64 ] && [ "$(sysctl -in sysctl.proc_translated 2>/dev/null || true)" = 1 ]; then
    exec /usr/bin/arch -arm64 /bin/sh ./run.sh "$@"
fi
command -v python3 >/dev/null || { echo "Python 3 required. Install Xcode Command Line Tools."; exit 1; }
[ -r ../M527/data/checksums ] || { echo "Missing sibling M527. Pull M527, M528 and M529 on m5242-pillow-talk."; exit 1; }
[ -r ../M528/graph.blood ] || { echo "Missing sibling M528. Pull M527, M528 and M529."; exit 1; }
work=$(mktemp -d "${TMPDIR:-/tmp}/osprey-scale.XXXXXXXX")
trap 'case "$work" in */osprey-scale.????????) rm -rf "$work";; esac' EXIT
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
export PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# Apple Command Line Tools may provide only 3.9. Prefer installed Python.
py=
extra=
check='import wgpu,numpy,psutil; assert wgpu.__version__=="0.31.1"'
if [ "${1:-}" = calibrate531 ] || [ "${1:-}" = calibrate532 ] || [ "${1:-}" = calibrate533 ] || [ "${1:-}" = campaign535 ]; then
    extra='scipy>=1.11,<2'
    check="$check; import scipy"
fi
for candidate in python3 python3.13 python3.12 python3.11; do
    if "$candidate" -c 'import sys; assert (3,11)<=sys.version_info[:2]<=(3,14)' 2>/dev/null; then
        py=$(command -v "$candidate")
        break
    fi
done
if [ -z "$py" ]; then
    [ "$os" = Darwin ] || fail 'Python 3.11 through 3.14 required.'
    echo 'Fetching a temporary Python 3.12 via pinned uv 0.8.22 for arm64.'
    curl -fL --proto '=https' --proto-redir '=https' --retry 2 --connect-timeout 20 \
         -o "$work/uv.tgz" https://github.com/astral-sh/uv/releases/download/0.8.22/uv-aarch64-apple-darwin.tar.gz
    [ "$(shasum -a 256 "$work/uv.tgz" | awk '{print $1}')" = \
        3f61099e261e449527141dbf125629fab33ad696468c8c90cebbac40185a306c ] || fail 'uv checksum mismatch.'
    tar -xzf "$work/uv.tgz" -C "$work"
    export UV_PYTHON_INSTALL_DIR="$work/managed" UV_CACHE_DIR="$work/cache"
    uv="$work/uv-aarch64-apple-darwin/uv"
    "$uv" --no-config venv --managed-python --python 3.12 "$work/venv"
    py="$work/venv/bin/python"
    "$uv" --no-config pip install --python "$py" --only-binary :all: 'numpy>=1.26,<3' 'wgpu==0.31.1' 'psutil>=6,<8' $extra
elif ! "$py" -c "$check" 2>/dev/null; then
    echo 'Installing NumPy, psutil and native WebGPU in a temporary environment.'
    "$py" -m venv "$work/venv"
    py="$work/venv/bin/python"
    "$py" -m pip install --only-binary=:all: 'numpy>=1.26,<3' 'wgpu==0.31.1' 'psutil>=6,<8' $extra
fi
if [ "$os" = Darwin ]; then
    "$py" -c 'import platform; assert platform.machine()=="arm64"' || fail 'Use a native arm64 Python.'
fi
echo 'Building Blood FP32 and parallel transport kernels.'
"$py" -B ../M527/bindings.py "$work/kernels.$ext" ../M527/*.blood ../M528/graph.blood
entry=benchmark.py
if [ "${1:-}" = campaign535 ]; then
    shift
    "$py" -B ../M535/campaign.py "$work/kernels.$ext" "$@"
    exit 0
fi
if [ "${1:-}" = generation534 ]; then
    shift
    "$py" -B ../M534/generation.py "$work/kernels.$ext" "$@"
    exit 0
fi
if [ "${1:-}" = calibrate533 ]; then
    shift
    "$py" -B ../M533/study533.py "$work/kernels.$ext" "$@"
    exit 0
fi
if [ "${1:-}" = calibrate532 ]; then
    shift
    exec_entry=../M532/study532.py
    "$py" -B "$exec_entry" "$work/kernels.$ext" "$@"
    exit 0
fi
if [ "${1:-}" = calibrate531 ]; then
    shift
    "$py" -B ../M531/study.py "$work/kernels.$ext" "$@"
    exit 0
fi
if [ "${1:-}" = compare ]; then
    entry=compare.py
    shift
elif [ "${1:-}" = profile ]; then
    entry=critical.py
    shift
fi
"$py" -B "$entry" "$work/kernels.$ext" "$@"
