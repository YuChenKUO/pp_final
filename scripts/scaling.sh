#!/bin/bash
# Walk-count scaling: time for a method to reach a known-feasible L+1 target from the old record.
# Usage: scripts/scaling.sh GPU SECONDS "MODE" "walks..." "seedfile n d w M" ...
# Prints: instance walks seed mode RESULT-line
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 secs=$2 mode=$3 walklist=$4; shift 4
for inst in "$@"; do
    read -r f n d w M <<< "$inst"
    for walks in $walklist; do
        for seed in ${SEEDS:-1 2}; do
            r=$(CUDA_VISIBLE_DEVICES=$gpu ${BIN:-bin/cwsa} "$n" "$d" "$w" "$M" $mode -init "$f" -restart 20000 \
                -walks "$walks" -iters 1e9 -time "$secs" -seed "$seed" -o /dev/null 2>&1 | grep RESULT)
            echo "A($n,$d,$w)>=$M walks=$walks seed=$seed ${mode%% *}: ${r#RESULT }"
        done
    done
done
