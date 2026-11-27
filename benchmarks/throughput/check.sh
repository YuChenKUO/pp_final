#!/bin/bash
# Same-search check for PT kernel variants: with equal seed and -iters, every variant must leave all
# walks in the same state (identical -check hash). Exit 1 on any mismatch. Run from the repo root:
#   benchmarks/throughput/check.sh            # -ptk 0/1/2/3 on three sizes, with -dcore's best-code copy on
#   GPU=1 VARIANTS="-ptk 0|-ptk 2 -ptb 512" benchmarks/throughput/check.sh
# Tabu is not checked this way: its near-list order comes from atomics, so tabu runs are not repeatable.
set -euo pipefail
BIN=${BIN:-bin/cwsa}; GPU=${GPU:-0}; D=benchmarks/echols/data
IFS='|' read -ra V <<<"${VARIANTS:--ptk 0|-ptk 1|-ptk 2 -ptb 64|-ptk 2 -ptb 128|-ptk 2 -ptb 256|-ptk 3 -ptb 64|-ptk 3 -ptb 128|-ptk 3 -ptb 256}"
OUT=$(mktemp -d); trap 'rm -rf "$OUT"' EXIT
bad=0
for c in "29 8 7 353 frontier_29_8_7_352 352" "31 8 8 1353 setA_31_8_8_1352 1352" \
         "62 10 8 3731 setA_62_10_8_3730 3730"; do
  read -r n d w M file keep <<<"$c"
  ref=
  for v in "${V[@]}"; do
    # -dcore 100 never fires in this short run but turns on the per-walk best-code snapshot path
    h=$(CUDA_VISIBLE_DEVICES=$GPU "$BIN" $n $d $w $M -pt 0.3 3.0 $v -dcore 100 -check -init $D/$file.txt \
        -keep $keep -seed 7 -walks 1024 -iters 40000 -o "$OUT/code.txt" | awk '/^CHECK/{print $2}' || true)  # exit 1 = not found, expected
    ref=${ref:-$h}
    [ "$h" = "$ref" ] && s=same || { s=DIFFERENT; bad=1; }
    echo "M=$M  $v  $h  $s"
  done
done
exit $bad
