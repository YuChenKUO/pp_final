#!/usr/bin/env bash
# Nsight Compute counters for the GPU performance note. Needs root on this machine
# (RmProfilingAdminOnly=1), so run it with sudo. Binaries are built as in README.md. It waits until the
# round-4 measurements have finished (RUN_DIR/ALL_DONE) and the GPU has no compute process, then profiles one launch of each kernel.
#
# Usage (from the repo root):
#   sudo -v      # on its own line, so the password prompt reads the terminal
#   sudo nohup bash docs/results/gpu-performance/ncu_round4.sh > scratch/gpu_perf/ncu_round4.out 2>&1 &
#   DRY=1 bash docs/results/gpu-performance/ncu_round4.sh      # print the commands only, no sudo needed
#
# Profiled, on the 12 stratified instances at a target beyond the best known code, 2,048 walks:
#   tabuKernel: default, -noslice, -nearcap 1, and the pre-optimisation binary (f838dab^)
#   PT walk kernel (annealKernel / ptWarpKernel / ptBlockKernel, whichever the default selects)
#   scanKernel and poolStep from PT+D-core with D-core every 2,000 steps (Phase 1 target)
# Sections: SpeedOfLight (+ roofline chart), ComputeWorkloadAnalysis, MemoryWorkloadAnalysis (+ tables), Occupancy,
# LaunchStats, WarpStateStats, SchedulerStats, WorkloadDistribution (per-SM balance). Binary: origin/main 5d525ec.
# --clock-control none keeps the GPU at its normal clocks (ncu would otherwise lock them to base).
# Results: scratch/gpu_perf/ncu_round4/*.ncu-rep and *.csv, owned by the invoking user at the end.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
RUN_DIR=${RUN_DIR:-scratch/gpu_perf/round4_20261202}
OUT=scratch/gpu_perf/ncu_round4
NCU=/usr/local/cuda/bin/ncu
DRY=${DRY:-0}
mkdir -p "$OUT"

if [[ $DRY != 1 ]]; then
    while [[ ! -f $RUN_DIR/ALL_DONE ]] || [[ -n $(nvidia-smi --query-compute-apps=pid --format=csv,noheader) ]]; do
        sleep 60
    done
    echo "start $(date)"
fi

cases=$(python3 -I -c '
import json
for s in json.load(open("docs/results/gpu-performance/strat/selection.json"))["cases"]:
    print(s["id"], s["n"], s["d"], s["w"], s["initial"], s["throughput_M"], s["phase1_target"])')

profile() {  # name kernel-regex launch-count binary args...
    local name=$1 regex=$2 count=$3
    shift 3
    local cmd=("$NCU" --clock-control none --target-processes all -k "regex:$regex" --launch-skip 3
               --launch-count "$count" --section SpeedOfLight --section SpeedOfLight_RooflineChart --section ComputeWorkloadAnalysis
               --section MemoryWorkloadAnalysis --section MemoryWorkloadAnalysis_Tables --section Occupancy
               --section LaunchStats --section WarpStateStats --section SchedulerStats --section WorkloadDistribution
               -f -o "$OUT/$name" "$@")
    if [[ $DRY == 1 ]]; then
        printf '%q ' "${cmd[@]}"
        echo
        return
    fi
    echo "== $name $(date +%T)"
    # cwsa exits with 1 when it finds no code, and ncu passes that on, so judge by the report file.
    CUDA_VISIBLE_DEVICES=0 timeout 3600 "${cmd[@]}" > "$OUT/$name.log" 2>&1 || true
    local rep
    for rep in "$OUT/$name.ncu-repz" "$OUT/$name.ncu-rep"; do
        if [[ -f $rep ]]; then
            "$NCU" --import "$rep" --csv --page details > "$OUT/$name.csv" 2>/dev/null || true
            return
        fi
    done
    echo "   no report: see $OUT/$name.log"
}

while read -r id n d w initial mt m1; do
    init=data/datasets/old_codes/codes/$id.txt
    walk=(-init "$init" -keep "$initial" -walks 2048 -seed 1 -iters 40000 -o "$OUT/code.txt")
    profile "${id}_tabu_default" tabuKernel 1 scratch/gpu_perf/bin/cwsa_5d525ec "$n" "$d" "$w" "$mt" -tabu -restart 20000 "${walk[@]}"
    profile "${id}_tabu_noslice" tabuKernel 1 scratch/gpu_perf/bin/cwsa_5d525ec "$n" "$d" "$w" "$mt" -tabu -restart 20000 -noslice "${walk[@]}"
    profile "${id}_tabu_nearcap1" tabuKernel 1 scratch/gpu_perf/bin/cwsa_5d525ec "$n" "$d" "$w" "$mt" -tabu -restart 20000 -nearcap 1 \
        "${walk[@]}"
    profile "${id}_tabu_pre_f838dab" tabuKernel 1 scratch/gpu_perf/bin/cwsa_pre_f838dab "$n" "$d" "$w" "$mt" \
        -tabu -restart 20000 "${walk[@]}"
    profile "${id}_pt_default" 'annealKernel|ptWarpKernel|ptBlockKernel' 1 scratch/gpu_perf/bin/cwsa_5d525ec "$n" "$d" "$w" "$mt" \
        -pt 0.3 3.0 -restart 20000 "${walk[@]}"
    profile "${id}_pt_dcore_scan_pool" 'scanKernel|poolStep' 2 scratch/gpu_perf/bin/cwsa_5d525ec "$n" "$d" "$w" "$m1" -pt 0.3 3.0 \
        -restart 20000 -deterministic -dcore-iters 2000 -pool-iters 5000 -dtheta 0.9 -init "$init" \
        -keep "$initial" -walks 2048 -seed 1 -iters 20000 -o "$OUT/code.txt"
done <<< "$cases"

if [[ $DRY != 1 ]]; then
    rm -f /tmp/nsight-compute-lock
    if [[ -n ${SUDO_UID:-} ]]; then
        chown -R "$SUDO_UID:$SUDO_GID" "$OUT"
    fi
    echo "done $(date)"
fi
