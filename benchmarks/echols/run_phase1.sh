#!/usr/bin/env bash
set -euo pipefail

usage() {
    printf 'Usage: bash benchmarks/echols/run_phase1.sh {local|teammate} [--dry-run]\n' >&2
    exit 2
}

if [[ $# -lt 1 || $# -gt 2 || ( $# -eq 2 && $2 != --dry-run ) ]]; then
    usage
fi
owner=$1
shift
case "$owner" in
    local) batches=(local:0:1 local:1:1 local:2:1 local:3:1) ;;
    teammate) batches=(teammate:0:1 teammate:0:2) ;;
    *) usage ;;
esac

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
cpu_list=$(PYTHONPATH=benchmarks/echols python3 - "${#batches[@]}" <<'PY'
import os
import sys

from monitor import spread_cpus

count = int(sys.argv[1])
allowed = sorted(os.sched_getaffinity(0))
if len(allowed) < count:
    sys.exit(f"Need {count} allowed logical CPUs for {count} parallel jobs.")
print(*spread_cpus(allowed, count))
PY
)
read -r -a cpus <<< "$cpu_list"
make bin/cwsa
mkdir -p benchmarks/echols/results
out=$(mktemp -d "benchmarks/echols/results/phase1-checkpoints-${owner}.XXXXXX")
printf 'Phase 1 output: %s\n' "$out"

pids=()
stop() {
    if (( ${#pids[@]} )); then
        kill -TERM "${pids[@]}" 2>/dev/null || true
        wait "${pids[@]}" || true
    fi
    exit 130
}
trap stop INT TERM
for i in "${!batches[@]}"; do
    batch=${batches[$i]}
    name=${batch//:/-}
    python3 -u benchmarks/echols/benchmark.py --assignment "$batch" --cpus "${cpus[$i]}" --out "$out/$name" "$@" \
        > "$out/$name.log" 2>&1 &
    pids+=("$!")
    printf '%s PID %d log %s\n' "$batch" "${pids[-1]}" "$out/$name.log"
done

status=0
for i in "${!pids[@]}"; do
    if wait "${pids[$i]}"; then
        printf '%s completed\n' "${batches[$i]}"
    else
        status=$?
        printf '%s failed (exit %d); see its log in %s\n' "${batches[$i]}" "$status" "$out" >&2
    fi
done
exit "$status"
