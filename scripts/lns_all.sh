#!/bin/bash
# Run LNS exact repair (-lns K) on each code file for SECONDS; improvements go to results/found/.
# Usage: scripts/lns_all.sh GPU K SECONDS file...   (file names a<n>.<d>.<w>.<M>[H])
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 K=$2 secs=$3; shift 3
mkdir -p results/found logs
[ -n "${LIST:-}" ] && set -- $(cat "$LIST")  # targets from a file instead of arguments
for f in "$@"; do
    b=$(basename "$f")
    IFS=. read -r n d w M <<< "$(echo "$b" | sed 's/^a//; s/[A-Za-z]*$//')"
    r=$(CUDA_VISIBLE_DEVICES=$gpu bin/cwsa "$n" "$d" "$w" 2 -lns "$K" -time "$secs" -init "$f" \
        -o "results/found/a$n.$d.$w.$((M + 1))" 2>&1)
    if echo "$r" | grep -q "profile overflow" && [ "$K" -gt 4 ]; then  # too many near words: retry with K=4
        r=$(CUDA_VISIBLE_DEVICES=$gpu bin/cwsa "$n" "$d" "$w" 2 -lns 4 -time "$secs" -init "$f" \
            -o "results/found/a$n.$d.$w.$((M + 1))" 2>&1)
        r="(K=4) $r"
    fi
    echo "$b: $(echo "$r" | grep -E 'profile|lns:|BUG|overflow|large|valid' | tr '\n' ' ')" >> "${LOG:-logs/lns.log}"
done
