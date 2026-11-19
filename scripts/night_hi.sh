#!/bin/bash
# d=12/14 follow-up, run after the daily quota reset on the least-used GPU (one GPU, so normal rate):
#  - near-miss entries: PT + difference core at two temperature ranges, SECS each (temperature comparison)
#  - stuck entries (best state = record + a duplicate word): LNS exact repair with K=6, 120 s each,
#    on the same GPU in parallel (it is mostly CPU work)
# Usage: BIN=... scripts/night_hi.sh NEARLIST STUCKLIST SECS
set -u
cd "$(dirname "$0")/.." || exit
near=$1 stuck=$2 secs=$3
gpu=$(nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits | sort -t, -k2 -n | head -1 | cut -d, -f1)
echo "$(date '+%F %T') using GPU $gpu"
for f in $(cat "$stuck"); do echo "$f"; done | LOG=logs/lns_hi.log xargs scripts/lns_all.sh "$gpu" 6 120 &
WALKS=2048 MODE="-pt 0.3 3.0 -dcore 10" LOG=logs/hunt_hi_T03.log LIST="$near" scripts/hunt.sh "$gpu" "$secs"
WALKS=2048 MODE="-pt 0.1 1.5 -dcore 10" LOG=logs/hunt_hi_T01.log LIST="$near" scripts/hunt.sh "$gpu" "$secs"
wait
echo "$(date '+%F %T') done"
