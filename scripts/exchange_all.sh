#!/bin/bash
# Run the exact 1-for-2 / 2-for-3 exchange search on each code file; improvements go to results/found/.
# Usage: scripts/exchange_all.sh GPU file...   (file names a<n>.<d>.<w>.<M>[H])
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1; shift
mkdir -p results/found
for f in "$@"; do
    b=$(basename "$f")
    IFS=. read -r n d w M <<< "$(echo "$b" | sed 's/^a//; s/[A-Za-z]*$//')"
    r=$(CUDA_VISIBLE_DEVICES=$gpu bin/cwsa "$n" "$d" "$w" 2 -exchange -init "$f" -o "results/found/a$n.$d.$w.$((M + 1))" 2>&1)
    echo "$b: $(echo "$r" | grep -E 'profile|exchange:|BUG|overflow|large|valid' | tr '\n' ' ')"
done
