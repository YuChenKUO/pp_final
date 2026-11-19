#!/bin/bash
# PT vs difference core vs PT + difference core on known-feasible L+1 targets, all on one GPU.
# Usage: SEEDS="1 2" scripts/combo.sh GPU SECONDS WALKS   -> logs/combo_gpu<GPU>.log
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 secs=$2 walks=$3
mkdir -p logs
targets=("data/seeds/d8/a29.8.7.351H 29 8 7 352" "data/seeds/d8/a33.8.7.557H 33 8 7 558"
         "data/seeds/d8/a48.8.6.671H 48 8 6 672" "data/seeds/d10/a57.10.8.2858H 57 10 8 2859")
for mode in "-pt 0.3 3.0" "-dcore 10" "-pt 0.3 3.0 -dcore 10"; do
    BIN=${BIN:-bin/cwsa} scripts/scaling.sh "$gpu" "$secs" "$mode" "$walks" "${targets[@]}" | sed "s|${mode%% *}:|[$mode]:|"
done > "logs/combo_gpu$gpu.log" 2>&1
