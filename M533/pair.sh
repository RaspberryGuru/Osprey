#!/bin/sh
# Use the exact same git archive on both hosts. No edits to the user's checkout.
set -eu
umask 077
mode=--full
where=local
for arg in "$@"; do
    case "$arg" in
        --full|--quick|--smoke) mode=$arg ;;
        --both) where=both ;;
        --local-only) where=local ;;
        --remote-only) where=remote ;;
        *) echo 'Options  --full | --quick | --smoke   --local-only | --both | --remote-only' >&2; exit 2 ;;
    esac
done
repo=${OSPREY_REPO:-$(cd "$(dirname "$0")/.." && pwd -P)}
rev=${OSPREY_REV:-$(git -C "$repo" rev-parse HEAD)}
dest=$(mktemp -d "$PWD/Osprey-M533-XXXXXXXX")
echo "Output directory · $dest"
echo "Version · $rev · $mode"
if ! git -C "$repo" cat-file -e "$rev^{commit}" 2>/dev/null; then
    repo="$dest/src"
    echo "Fetching pinned Osprey sources from GitHub."
    git init -q "$repo"
    GIT_TERMINAL_PROMPT=0 git -C "$repo" fetch --quiet --depth=1 https://github.com/RaspberryGuru/Osprey.git "$rev"
fi
git -C "$repo" archive --format=zip -o "$dest/bench.zip" "$rev" M527 M528 M529 M531 M532 M533
digest=$(shasum -a 256 < "$dest/bench.zip" | awk '{print $1}')
cd "$dest"
mkdir code
unzip -q bench.zip -d code
local_run() {
    echo "Local benchmark · $dest/local.json"
    /usr/bin/caffeinate -i /bin/sh code/M533/run.sh "$mode" --out "$dest/local.json"
}
check_host() {
    : "${OSPREY_HOST:?Missing rental host}" "${OSPREY_PORT:?Missing SSH port}" "${OSPREY_PIN:?Missing host fingerprint}" "${OSPREY_USER:?Missing rental user}"
    echo "Verifying rental SSH fingerprint before login."
    ssh-keyscan -T 10 -p "$OSPREY_PORT" "$OSPREY_HOST" > keys 2>/dev/null || true
    while IFS= read -r key; do
        case "$key" in '#'*|'') continue;; esac
        fp=$(printf '%s\n' "$key" | ssh-keygen -E sha256 -lf - | awk '{print $2}')
        if [ "$fp" = "$OSPREY_PIN" ]; then printf '%s\n' "$key" > known_hosts; break; fi
    done < keys
    if [ ! -s known_hosts ]; then
        echo 'HOLD · Unable to verify this rental. Check endpoint and fingerprint in RentAMac.' >&2
        exit 1
    fi
    echo "Verified · $OSPREY_PIN"
}
remote_run() {
    remote=$(cat <<'REMOTE'
set -eu
umask 077
exec 3>&1 1>&2
job=$(mktemp -d "$HOME/osprey533-XXXXXXXX")
echo "Rental working directory · $job"
cd "$job"
cat > incoming.zip
echo "$1  incoming.zip" | shasum -a 256 -c -
unzip -q incoming.zip
echo OSPREY533_READY >&3
sysctl machdep.cpu.brand_string hw.memsize
mkdir results
rc=0
/usr/bin/caffeinate -i /bin/sh M533/run.sh "$2" --out "$job/results/rental.json" </dev/null || rc=$?
cd results
if [ -s rental.json ]; then
    zip -q ../report.zip rental.*
    echo OSPREY533_START >&3
    base64 < ../report.zip >&3
    printf "\nOSPREY533_END\n" >&3
fi
exit "$rc"
REMOTE
)
    code=0
    ssh -T -p "$OSPREY_PORT" -o ConnectTimeout=18 -o ServerAliveInterval=15 -o ServerAliveCountMax=6 \
      -o ForwardAgent=no -o ClearAllForwardings=yes -o PubkeyAuthentication=no \
      -o ControlMaster=no -o ControlPath=none -o StrictHostKeyChecking=yes -o UpdateHostKeys=no \
      -o "UserKnownHostsFile=\"$dest/known_hosts\"" -o GlobalKnownHostsFile=/dev/null \
      "$OSPREY_USER@$OSPREY_HOST" "/bin/sh -c '$remote' sh $digest $mode" < bench.zip > transfer.txt || code=$?
    if ! grep -q '^OSPREY533_END$' transfer.txt; then
        echo 'No complete rental export received. The local run can still finish.' >&2
        return 1
    fi
    awk '/^OSPREY533_START$/{on=1;next}/^OSPREY533_END$/{exit}on' transfer.txt |
        /usr/bin/base64 -D > rental.zip || return 1
    unzip -tq rental.zip || return 1
    unzip -p rental.zip rental.json > rental.json || return 1
    if [ "$code" = 0 ]; then unzip -p rental.zip rental.profile.json > rental.profile.json || return 1; fi
    echo "Rental report received · $dest/rental.zip"
    return "$code"
}
rc=0
if [ "$where" = local ]; then
    local_run || rc=1
else
    check_host
    if [ "$where" = both ]; then
        (
            until grep -q '^OSPREY533_READY$' transfer.txt 2>/dev/null || [ -e remote-ended ]; do sleep 1; done
            echo "Starting local benchmark in parallel · $dest/local.log" >&2
            local_run > local.log 2>&1
        ) &
        pid=$!
    fi
    remote_run || rc=1
    touch remote-ended
    if [ "$where" = both ]; then
        echo 'Collecting local results.'
        wait "$pid" || rc=1
        tail -10 local.log || true
    fi
fi
if [ "$rc" = 0 ] && [ "$mode" = --full ]; then
    case "$where" in
        both) set -- local.json rental.json ;;
        local) set -- local.json ;;
        remote) set -- rental.json ;;
    esac
    python3 -B code/M533/compare533.py "$@" comparison.html || rc=1
fi
set --
for f in local.json local.profile.json rental.json rental.profile.json comparison.html; do
    if [ -s "$f" ]; then set -- "$@" "$f"; fi
done
if [ "$#" -gt 0 ]; then
    zip -q Osprey-M533-results.zip "$@"
    echo "Share this export · $dest/Osprey-M533-results.zip"
else
    echo 'No reports available. Check terminal output and local.log.' >&2
    rc=1
fi
if [ "$rc" != 0 ]; then echo 'HOLD · Check for incomplete or mismatched reports.' >&2; fi
exit "$rc"
