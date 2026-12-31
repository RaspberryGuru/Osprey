#!/bin/sh
# Requires Blood 0.0.28 on PATH. Keep generated files outside the source tree.
set -eu
cd "$(dirname "$0")/.."
testdir=$(mktemp -d "${TMPDIR:-/tmp}/test5216.XXXXXXXX")
trap 'rm -rf "$testdir"' EXIT
flags="-std=c11 -Wall -Wextra -Werror -pedantic -O2 -pthread"
cc $flags bench/pool.c bench/test_pool.c -o "$testdir/pool"
cc $flags bench/pool.c bench/schedule.c bench/test_schedule.c -o "$testdir/schedule" -lm
"$testdir/pool"
"$testdir/schedule"
cp blood/*.blood "$testdir/"
(cd "$testdir" && blood check && blood test --release)
