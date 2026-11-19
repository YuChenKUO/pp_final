#!/bin/bash
# Alternate the two improvers on a set of entries: PT + difference core for PT_SECS, then LNS (K=6, falls
# back to 4) for LNS_SECS, each time from the current best code in results/found/. Stops after CYCLES or when a
# whole cycle improves nothing. Usage: BIN=... scripts/alternate.sh GPU PT_SECS LNS_SECS CYCLES key...
# (keys like a49.10.8)
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 pts=$2 lnss=$3 cycles=$4; shift 4
best() { ls results/found | grep "^$1\." | sort -t. -k4,4n | tail -1; }
for c in $(seq 1 "$cycles"); do
    before=$(for k in "$@"; do best "$k"; done | tr '\n' ' ')
    for k in "$@"; do
        WALKS=2048 MODE="-pt 0.3 3.0 -dcore 10" LOG=logs/alt_pt.log scripts/hunt.sh "$gpu" "$pts" "results/found/$(best "$k")"
        LOG=logs/alt_lns.log scripts/lns_all.sh "$gpu" 6 "$lnss" "results/found/$(best "$k")"
    done
    after=$(for k in "$@"; do best "$k"; done | tr '\n' ' ')
    echo "$(date +%H:%M) cycle $c: $after"
    [ "$before" != "$after" ] || break
done
