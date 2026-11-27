#!/bin/bash
# Stage-1 walk-count screen on the pilot suite (the only suite allowed for tuning -walks):
# one harness run per walk count, methods interleaved inside each run. Usage from the repo root:
#   scripts/walks_sweep.sh OUTDIR [SECONDS] [SEEDS] [WALKS...]
# Afterwards: python3 benchmarks/echols/merge.py --out OUTDIR/merged OUTDIR/w*
set -euo pipefail
OUT=$1; SECS=${2:-60}; SEEDS=${3:-1,2}; shift $(($# < 3 ? $# : 3))
WALKS=("$@"); [ ${#WALKS[@]} -gt 0 ] || WALKS=(1024 2048 4096 8192)
METHODS=${METHODS:-gpu_tabu,dcore,pt,pt_dcore}
mkdir -p "$OUT"
for w in "${WALKS[@]}"; do
  echo "== $(date '+%F %T') walks=$w"
  python3 benchmarks/echols/benchmark.py --suite pilot --methods "$METHODS" --seeds "$SEEDS" \
    --seconds "$SECS" --cpu-workers 8 --walks "$w" --gpu "${GPU:-0}" --out "$OUT/w$w"
done
echo "== $(date '+%F %T') done"
