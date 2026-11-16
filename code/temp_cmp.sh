#!/bin/bash
# Temperature comparison for PT + difference core: for every target, run T 0.3..3.0 then T 0.1..1.5
# back to back (paired results even if stopped early). Logs: hunt_tcmp_T03.log / hunt_tcmp_T01.log
# Usage: BIN=... ./temp_cmp.sh GPU SECONDS LISTFILE
set -u
cd "$(dirname "$0")"
gpu=$1 secs=$2 list=$3
for f in $(cat "$list"); do
    WALKS=2048 MODE="-pt 0.3 3.0 -dcore 10" LOG=hunt_tcmp_T03.log ./hunt.sh "$gpu" "$secs" "$f"
    WALKS=2048 MODE="-pt 0.1 1.5 -dcore 10" LOG=hunt_tcmp_T01.log ./hunt.sh "$gpu" "$secs" "$f"
done
