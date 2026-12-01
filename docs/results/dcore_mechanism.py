#!/usr/bin/env python3
"""Classify Phase 1 D-core rounds by outcome, per (d, w) group and engine.

Each D-core round ends in one of six outcomes, read from the raw trial logs:
  dead        exact clique search proves the backbone cannot reach the target size
  budget      host clique search exhausts its node budget (no conclusion)
  pool_large  more than 2,000 candidates: no exact clique search, walks are reseeded
  enum_fail   more than the candidate limit: no pool at all, walks are reseeded
  gpu_done    the GPU pool search completes the code
  cpu_done    the host clique search completes the code
Only rounds that start within the first 300 seconds are counted, matching the timed metric.
The walk-move ratio pairs each D-core trial with its plain-engine trial (same target and seed)
from phase1-dcore-overhead.csv, using pairs in which both trials miss within 300 seconds.

Usage:
  python3 docs/results/dcore_mechanism.py --log-root <local logs> --log-root <teammate logs>
"""

import argparse
import collections
import csv
import json
import re
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LIMIT = 300.0
MANIFEST = ROOT / "data/datasets/old_codes/phase1_candidates.json"
OVERHEAD = HERE / "phase1-dcore-overhead.csv"
ENGINES = {"dcore": ("tabu", "gpu_tabu"), "pt_dcore": ("PT", "pt")}
OUTCOMES = ["dead", "budget", "pool_large", "enum_fail", "gpu_done", "cpu_done"]

PROGRESS = re.compile(r"^\s*t=\d+\s+best cost=\d+\s+([\d.]+)s")
HOST_END = re.compile(r"^\s*dcore [\d.]+s \(started ([\d.]+)s\).*\((exact|budget hit, lower bound)\)(.*)$")
POOL_LARGE = re.compile(r"^\s*dcore ([\d.]+)s: theta [\d.]+, backbone \d+, pool \d+ too large")
GPU_DONE = re.compile(r"^\s*dcore ([\d.]+)s: theta .*GPU pool search found it")
ENUM_FAIL = re.compile(r"^\s*dcore: pool enumeration unavailable")
POOL_SIZE = re.compile(r"pool (\d+)")


def parse(log):
    """Return outcome counts and pool sizes of rounds starting within LIMIT seconds."""
    counts, pools, now = collections.Counter(), [], 0.0
    for line in log.open(errors="replace"):
        if m := PROGRESS.match(line):
            now = float(m[1])
            continue
        outcome, start = None, None
        if m := HOST_END.match(line):
            start = float(m[1])
            if m[2] == "budget hit, lower bound":
                outcome = "budget"
            elif "CODE COMPLETED" in m[3]:
                outcome = "cpu_done"
            else:
                outcome = "dead"
        elif m := POOL_LARGE.match(line):
            outcome, start = "pool_large", float(m[1])
        elif m := GPU_DONE.match(line):
            outcome, start = "gpu_done", float(m[1])
        elif ENUM_FAIL.match(line):
            outcome, start = "enum_fail", now  # the line has no timestamp; use the last progress time
        if outcome and start <= LIMIT:
            counts[outcome] += 1
            if outcome != "enum_fail" and (p := POOL_SIZE.search(line)):
                pools.append(int(p[1]))
    return counts, pools


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log-root", action="append", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=HERE / "phase1-dcore-mechanism.csv")
    a = ap.parse_args()

    cases = {c["id"]: c for c in json.loads(MANIFEST.read_text())["cases"]}

    def group(case):
        return (cases[case]["d"], cases[case]["w"])

    rounds = collections.defaultdict(collections.Counter)
    pools = collections.defaultdict(list)
    trials = collections.Counter()
    per_trial = collections.defaultdict(list)  # rounds of each trial; a few trials run thousands
    seen = set()
    for root in a.log_root:
        for log in sorted(root.glob("*/trials/*/seed*/*/stdout.log")):
            method, seed, case = log.parts[-2], log.parts[-3], log.parts[-4]
            if method not in ENGINES or (case, seed, method) in seen:
                continue
            seen.add((case, seed, method))
            counts, sizes = parse(log)
            key = (group(case), method)
            rounds[key] += counts
            pools[key] += sizes
            trials[key] += 1
            per_trial[key].append(sum(counts.values()))

    steps = {}
    for row in csv.DictReader(OVERHEAD.open()):
        steps[(row["case"], row["seed"], row["method"])] = (
            int(row["steps_300s"]),
            row["timed_success"] == "1",
        )
    ratios = collections.defaultdict(list)
    for (case, seed, method), (n, ok) in steps.items():
        if method in ENGINES and (case, seed, ENGINES[method][1]) in steps:
            base, base_ok = steps[(case, seed, ENGINES[method][1])]
            if not ok and not base_ok and base > 0:
                ratios[(group(case), method)].append(n / base)

    fields = ["d", "w", "engine", "trials", "rounds_300s", "rounds_per_trial", "median_rounds_per_trial"]
    fields += [f"{o}_pct" for o in OUTCOMES] + ["median_pool", "failed_pairs", "median_move_ratio"]
    with a.output.open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=fields)
        out.writeheader()
        for key in sorted(trials):
            (d, w), method = key
            total = sum(rounds[key].values())
            row = dict(d=d, w=w, engine=ENGINES[method][0], trials=trials[key], rounds_300s=total)
            row["rounds_per_trial"] = f"{total / trials[key]:.1f}"
            row["median_rounds_per_trial"] = statistics.median(per_trial[key])
            for o in OUTCOMES:
                row[f"{o}_pct"] = f"{100 * rounds[key][o] / total:.1f}" if total else ""
            row["median_pool"] = statistics.median(pools[key]) if pools[key] else ""
            row["failed_pairs"] = len(ratios[key])
            row["median_move_ratio"] = f"{statistics.median(ratios[key]):.2f}" if ratios[key] else ""
            out.writerow(row)
    print(f"wrote {a.output} from {len(seen)} trial logs")


if __name__ == "__main__":
    main()
