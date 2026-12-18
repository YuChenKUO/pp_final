#!/usr/bin/env bash
# Camera-ready runs B1, B2, B4 (B1 pre-registered in B1_PLAN.md). One GPU per invocation; run several
# invocations with different shards on different dedicated RTX 4090s.
#
#   benchmarks/echols/camera_ready/run.sh <B1|B2|B4> <gpu-uuid> <cpus> <outdir> [shard] [nshards]
#
# outdir must be on a local disk. Binary: bin/cwsa-6794cb6, the binary of the main paired runs.
# Run from a checkout of this repository; build the binary first with
#   git worktree add /tmp/b 6794cb6 && make -C /tmp/b bin/cwsa && cp /tmp/b/bin/cwsa bin/cwsa-6794cb6
set -eu
exp=$1 uuid=$2 cpus=$3 out=$4 shard=${5:-0} nshards=${6:-1}
cd "$(dirname "$0")/../../.."
here=benchmarks/echols/camera_ready
bin=${BIN:-bin/cwsa-6794cb6}
d108=old233_25_10_8,old233_43_10_8,old233_47_10_8,old233_48_10_8,old233_49_10_8,old233_50_10_8,old233_51_10_8,old233_52_10_8,old233_54_10_8,old233_55_10_8,old233_56_10_8,old233_57_10_8,old233_58_10_8,old233_59_10_8,old233_60_10_8,old233_61_10_8,old233_62_10_8,old233_63_10_8,old233_64_10_8
d107=$(grep '_10_7$' $here/primary107.txt | paste -sd,)
shard_of() {  # every nshards-th case starting at shard
  tr ',' '\n' <<<"$1" | awk -v k="$shard" -v n="$nshards" 'NR % n == k' | paste -sd,
}
run() {  # <name> <pairs> <cases> <seeds>
  local o=$out/$1-s$shard
  mkdir -p "$out"
  python3 -u benchmarks/echols/benchmark.py --pairs "$2" --cases "$3" --seeds "$4" --seconds 300 \
    --cpu-workers 4 --cpus "$cpus" --gpu "$uuid" --manifest data/datasets/old_codes/phase1_candidates.json \
    --ours-bin "$bin" --out "$o" >"$o.log" 2>&1
}
case $exp in
B1)  # pre-registered in B1_PLAN.md: 107 primary targets, new seeds 6-10
  run b1 gpu_tabu:pt_dcore_b1m "$(shard_of "$(paste -sd, $here/primary107.txt)")" 6,7,8,9,10 ;;
B2)  # node budget on the 19 (10,8) targets, seeds 1-5; dcore / pt_dcore use the default 1e7 nodes
  c=$(shard_of $d108)
  run b2_tabu_e7 dcore_b1m:dcore "$c" 1,2,3,4,5
  run b2_tabu_e5 dcore_b1m:dcore_b1e5 "$c" 1,2,3,4,5
  run b2_pt_e7 pt_dcore_b1m:pt_dcore "$c" 1,2,3,4,5
  run b2_pt_e5 pt_dcore_b1m:pt_dcore_b1e5 "$c" 1,2,3,4,5 ;;
B4)  # reseeding test on the 17 primary (10,7) targets
  run b4 dcore_b1m:dcore_b1m_noreseed "$(shard_of "$d107")" 1,2,3,4,5 ;;
*) echo "unknown experiment $exp" >&2; exit 2 ;;
esac
