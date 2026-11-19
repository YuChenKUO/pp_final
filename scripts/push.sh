#!/bin/bash
# Keep extending one code: starting from results/found/a<n>.<d>.<w>.<M>, try M+1, M+2, ... until a try fails.
# Usage: scripts/push.sh GPU SECONDS n d w M
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 secs=$2 n=$3 d=$4 w=$5 M=$6
while [ -f "results/found/a$n.$d.$w.$M" ]; do
    python3 -I src/verify.py "results/found/a$n.$d.$w.$M" || exit 1
    scripts/hunt.sh "$gpu" "$secs" "results/found/a$n.$d.$w.$M"
    M=$((M + 1))
done
echo "stopped: no code of size $M found in ${secs}s"
