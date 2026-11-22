#!/bin/bash
# Compare no sharing / ladder sharing / global sharing (PT only) on targets that are solvable: each target is
# a code from results/found, truncated to M-1 words (-keep), and the search must find an M-word code.
# BACK=k drops the last k words of the seed (default 1; larger k = harder).
# Usage: BIN=bin/cwsa_v2 scripts/share_cmp.sh GPU SECONDS "seeds" key:M ...   (keys like a33.8.7:558)
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 secs=$2 seeds=$3; shift 3
for kv in "$@"; do
    key=${kv%%:*} M=${kv##*:}
    IFS=. read -r n d w <<< "${key#a}"
    for s in $seeds; do
        for cfg in "none:" "ladder:-share 8" "all:-share 8 -shareall"; do
            label=${cfg%%:*} flags=${cfg#*:}
            r=$(CUDA_VISIBLE_DEVICES=$gpu ${BIN:-bin/cwsa} "$n" "$d" "$w" "$M" -init results/found/$key.$M -keep $((M - ${BACK:-1})) \
                -walks ${WALKS:-2048} -iters 1e9 -pt 0.1 1.5 $flags -seed "$s" -time "$secs" -o /dev/null 2>&1 | grep RESULT)
            echo "A($n,$d,$w)=$M $label seed$s $r"
        done
    done
done
echo finished
