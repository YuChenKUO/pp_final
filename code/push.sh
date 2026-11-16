#!/bin/bash
# Keep extending one code: starting from found/a<n>.<d>.<w>.<M>, try M+1, M+2, ... until a try fails.
# Usage: ./push.sh GPU SECONDS n d w M
set -u
cd "$(dirname "$0")"
gpu=$1 secs=$2 n=$3 d=$4 w=$5 M=$6
while [ -f "found/a$n.$d.$w.$M" ]; do
    python3 -I verify.py "found/a$n.$d.$w.$M" || exit 1
    ./hunt.sh "$gpu" "$secs" "found/a$n.$d.$w.$M"
    M=$((M + 1))
done
echo "stopped: no code of size $M found in ${secs}s"
