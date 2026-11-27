#!/bin/bash
# Steady-state throughput of bin/cwsa kernel variants: walks*(I2-I1)/(t2-t1), so start-up and
# initialisation cancel out. Run from the repo root:
#   benchmarks/throughput/bench.sh                     # PT variants and tabu block sizes, 5 sizes
#   GPU=1 WALKS=2048 CASES=small benchmarks/throughput/bench.sh
#   CONFIGS="-pt 0.3 3.0 -ptk 2 -ptb 256" benchmarks/throughput/bench.sh   # one configuration
# Prints one line per (case, configuration); tabu counts steps (each step scans 2*w*(n-w) swaps),
# PT counts single-swap proposals, so the two columns are not comparable with each other.
set -euo pipefail
BIN=${BIN:-bin/cwsa}; GPU=${GPU:-0}; WALKS=${WALKS:-2048}; D=benchmarks/echols/data
OUT=$(mktemp -d); trap 'rm -rf "$OUT"' EXIT
ALL=("29 8 7 353 frontier_29_8_7_352 352" "27 8 8 777 frontier_27_8_8_776 776"
     "31 8 8 1353 setA_31_8_8_1352 1352" "47 8 7 2517 setA_47_8_7_2516 2516"
     "62 10 8 3731 setA_62_10_8_3730 3730")
case ${CASES:-all} in small) CL=("${ALL[0]}" "${ALL[2]}");; all) CL=("${ALL[@]}");; esac
if [ -n "${CONFIGS:-}" ]; then CF=("$CONFIGS"); else
  CF=("-pt 0.3 3.0 -ptk 0" "-pt 0.3 3.0 -ptk 1" "-pt 0.3 3.0 -ptk 2 -ptb 64"
      "-pt 0.3 3.0 -ptk 2 -ptb 128" "-pt 0.3 3.0 -ptk 2 -ptb 256"
      "-tabu -restart 20000 -tb 128" "-tabu -restart 20000 -tb 256"); fi
run() {  # prints "moves secs"
  CUDA_VISIBLE_DEVICES=$GPU "$BIN" "$@" -o "$OUT/code.txt" | grep '^RESULT' |
    sed -E 's/.*moves=([0-9]+) secs=([0-9.]+).*/\1 \2/'
}
for c in "${CL[@]}"; do
  read -r n d w M file keep <<<"$c"
  for cfg in "${CF[@]}"; do
    if [[ $cfg == *-tabu* ]]; then I1=10000 I2=50000; else I1=50000 I2=250000; fi
    [[ $cfg == *"-ptk 1"* && $M -gt 4096 ]] && continue
    read -ra cfga <<<"$cfg"
    common=("$n" "$d" "$w" "$M" "${cfga[@]}" -init "$D/$file.txt" -keep "$keep" -seed 1 -walks "$WALKS")
    read -r m1 t1 < <(run "${common[@]}" -iters $I1)
    read -r m2 t2 < <(run "${common[@]}" -iters $I2)
    if [ "$m1" != $I1 ] || [ "$m2" != $I2 ]; then echo "M=$M $cfg: stopped early (found?), skipped"; continue; fi
    python3 -c "print(f'M={$M:<5} {\"$cfg\":<34} {$WALKS*($m2-$m1)/($t2-$t1)/1e6:9.2f} M/s')"
  done
done
