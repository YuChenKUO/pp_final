#!/bin/bash
# PT vs difference core vs PT + difference core on known-feasible L+1 targets, all on one GPU.
# Usage: SEEDS="1 2" ./combo.sh GPU SECONDS WALKS   -> combo_gpu<GPU>.log
set -u
cd "$(dirname "$0")"
gpu=$1 secs=$2 walks=$3
targets=("seeds/d8/a29.8.7.351H 29 8 7 352" "seeds/d8/a33.8.7.557H 33 8 7 558"
         "seeds/d8/a48.8.6.671H 48 8 6 672" "seeds/d10/a57.10.8.2858H 57 10 8 2859")
for mode in "-pt 0.3 3.0" "-dcore 10" "-pt 0.3 3.0 -dcore 10"; do
    BIN=${BIN:-./cwsa} ./scaling.sh "$gpu" "$secs" "$mode" "$walks" "${targets[@]}" | sed "s|${mode%% *}:|[$mode]:|"
done > "combo_gpu$gpu.log" 2>&1
