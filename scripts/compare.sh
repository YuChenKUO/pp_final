#!/bin/bash
# Recovery benchmark: drop DROP words from a record code and ask each method to get back to the
# record size within SECONDS; prints one RESULT line per (instance, method, seed).
# Usage: scripts/compare.sh GPU SECONDS DROP "seedfile n d w M" ...
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 secs=$2 drop=$3; shift 3
for inst in "$@"; do
    read -r f n d w M <<< "$inst"
    for seed in 1 2 3; do
        IFS="|" read -ra modes <<< "${MODES:--tabu|-dcore 5}"
        for mode in "${modes[@]}"; do
            r=$(CUDA_VISIBLE_DEVICES=$gpu ${BIN:-bin/cwsa} "$n" "$d" "$w" "$M" $mode -init "$f" -keep $((M - drop)) \
                -restart 20000 -walks 1024 -iters 1e9 -time "$secs" -seed "$seed" -o /dev/null 2>&1 | grep RESULT)
            echo "A($n,$d,$w)=$M seed=$seed ${mode%% *}: $r"
        done
    done
done
