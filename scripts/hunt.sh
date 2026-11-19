#!/bin/bash
# Try to beat records: for each seed file a<n>.<d>.<w>.<M>[H], search for an (n,d,w) code of size M+1
# starting from the record code. Found codes go to results/found/, one line per attempt to logs/hunt_gpu<G>.log.
# Usage: scripts/hunt.sh GPU SECONDS seedfile...
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 secs=$2; shift 2
mkdir -p results/found logs
[ -n "${LIST:-}" ] && set -- $(cat "$LIST")  # targets from a file instead of arguments
for f in "$@"; do
    IFS=. read -r n d w M <<< "$(basename "$f" | sed 's/^a//; s/[A-Za-z]*$//')"
    out=results/found/a$n.$d.$w.$((M + 1))
    r=$(CUDA_VISIBLE_DEVICES=$gpu ${BIN:-bin/cwsa} "$n" "$d" "$w" $((M + 1)) ${MODE:--tabu} -init "$f" \
        -walks ${WALKS:-1024} -iters 1e9 -restart 20000 -time "$secs" -o "$out" 2>&1)
    echo "A($n,$d,$w) >= $((M + 1)) ? $(echo "$r" | grep -E 'RESULT|BUG|valid' | tr '\n' ' ')" >> "${LOG:-logs/hunt_gpu$gpu.log}"
done
