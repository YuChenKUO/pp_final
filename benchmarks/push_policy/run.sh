#!/bin/bash
# Controlled comparison of the record-push scheduling policies (Thompson sampling vs fixed rotation).
# Both arms get the same 40 entries (entries.txt: a seeded sample of the rule-selected d=8,10 entries
# with M <= 4000 whose record comes from a recent contributor), start from the same table record codes
# (empty found dir), the same binary, base slice, elite hand-off and scheduler seed, and the same wall
# time on one GPU each, run at the same time. Replicate 2 swaps the GPUs.
# Usage: BIN=bin/cwsa_v4 benchmarks/push_policy/run.sh REP HOURS GPU_THOMPSON GPU_CYCLE
set -u
cd "$(dirname "$0")/../.." || exit
rep=$1 hours=$2 gt=$3 gc=$4
out=benchmarks/push_policy/results/rep$rep
for arm in thompson cycle; do
    g=$gt
    [ "$arm" = cycle ] && g=$gc
    mkdir -p "$out/$arm"
    python3 -I scripts/auto_push.py --gpus "$g" --hours "$hours" --policy "$arm" --seed "$rep" \
        --d 8,10 --maxM 4000 --entries benchmarks/push_policy/entries.txt \
        --found-dir "$out/$arm/found" --log-dir "$out/$arm/logs" > "$out/$arm/driver.out" 2>&1 &
done
wait
