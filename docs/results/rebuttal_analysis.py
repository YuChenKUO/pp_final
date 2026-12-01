"""Rebuttal analyses from the frozen Phase 1 data (no new runs).

Usage: python3 rebuttal_analysis.py [LOG_ROOT ...]

Without LOG_ROOT it prints the trial-level analyses from phase1-trials.csv. With the Phase 1 log
roots (see README.md for the teammate logs in commit 392ddad) it also summarizes D-core rounds:
pool enumeration time, pools over the 2^20 limit, and which completion path each round took.

1. Success by (d, w) group, with paired target-bootstrap intervals (critique M2, R2 minor 4).
2. Completion-attributed successes versus paired net gains (R2-4).
3. Monitor status by method (M4) and allocation reruns by method (R2 minor 2).
4. Median time to solution over all trials, a miss counted as infinite (minor 1).
"""

import csv
import random
import re
import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
from statistics import median

GPU = ("gpu_tabu", "dcore", "pt", "pt_dcore", "lns")
COMPARISONS = (("dcore", "gpu_tabu"), ("pt_dcore", "gpu_tabu"), ("pt_dcore", "pt"))
SEEDS = 5


def load():
    rows = list(csv.DictReader(Path(__file__).with_name("phase1-trials.csv").open(newline="")))
    # One row per (case, seed, method); an allocation rerun replaces its original.
    kept = {}
    for row in rows:
        if row["method"] in GPU:
            key = (row["case"], row["seed"], row["method"])
            if key not in kept or row["batch"] == "allocation_rerun":
                kept[key] = row
    return rows, kept


def triple(case):
    return tuple(map(int, re.match(r"old233_(\d+)_(\d+)_(\d+)", case).groups()))


def ok(row, column):
    return row[column] == "SUCCESS"


def bootstrap(diffs, draws=20000, seed=1):
    scale = 100 / (SEEDS * len(diffs))
    rng = random.Random(seed)
    stats = sorted(sum(rng.choice(diffs) for _ in diffs) * scale for _ in range(draws))
    return sum(diffs) * scale, stats[int(0.025 * draws)], stats[int(0.975 * draws) - 1]


def label(case):
    return triple(case)[1], min(triple(case)[2], 9)


def groups(kept):
    cases = sorted({case for case, _, _ in kept})
    solved = defaultdict(Counter)  # (case, column) -> method -> successes
    for (case, _, method), row in kept.items():
        for column in ("work_outcome", "timed_outcome"):
            solved[case, column][method] += ok(row, column)
    print("## 1. Success by (d, w); w=9 means w>=9. Paired change in pp [95% CI] over targets")
    for column in ("timed_outcome", "work_outcome"):
        print(f"\n{column}")
        print(
            "| d | w | targets | "
            + " | ".join(GPU)
            + " | "
            + " | ".join(f"{a}-{b}" for a, b in COMPARISONS)
            + " |"
        )
        subsets = sorted({label(c) for c in cases}) + ["all"]
        for subset in subsets:
            sub = [c for c in cases if subset == "all" or label(c) == subset]
            counts = [sum(solved[c, column][m] for c in sub) for m in GPU]
            cis = []
            for a, b in COMPARISONS:
                point, low, high = bootstrap([solved[c, column][a] - solved[c, column][b] for c in sub])
                cis.append(f"{point:+.1f} [{low:+.1f}, {high:+.1f}]")
            d, w = subset if subset != "all" else ("all", "")
            print(
                f"| {d} | {w} | {len(sub)} | " + " | ".join(map(str, counts)) + " | " + " | ".join(cis) + " |"
            )

    print("\nTargets solved (timed, any seed) by exactly one of gpu_tabu and pt_dcore:")
    by_method = defaultdict(set)
    for (case, _, method), row in kept.items():
        if ok(row, "timed_outcome"):
            by_method[method].add(case)
    for a, b in (("gpu_tabu", "pt_dcore"), ("pt_dcore", "gpu_tabu")):
        only = sorted(by_method[a] - by_method[b], key=triple)
        target = {case: kept[case, "1", a]["target"] for case in only}
        print(
            f"  {a} only ({len(only)}):",
            ", ".join(f"A({n},{d},{w})>={target[f'old233_{n}_{d}_{w}']}" for n, d, w in map(triple, only)),
        )


def attribution(kept):
    print("\n## 2. Completion-attributed successes versus paired net change")
    print(
        "| engine | checkpoint | completed by core | plain pair also solved | gains | gains by completion | losses | net |"
    )
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for engine, base in (("pt_dcore", "pt"), ("dcore", "gpu_tabu")):
        for column in ("work_outcome", "timed_outcome"):
            mine = [(k, r) for k, r in kept.items() if k[2] == engine]
            completed = [(k, r) for k, r in mine if ok(r, column) and r["completed_by_core"] == "1"]
            both = sum(ok(kept[k[0], k[1], base], column) for k, _ in completed)
            gains = [(k, r) for k, r in mine if ok(r, column) and not ok(kept[k[0], k[1], base], column)]
            losses = sum(not ok(r, column) and ok(kept[k[0], k[1], base], column) for k, r in mine)
            by_core = sum(r["completed_by_core"] == "1" for _, r in gains)
            print(
                f"| {engine} | {column.split('_')[0]} | {len(completed)} | {both} | {len(gains)} | {by_core} | {losses} | {len(gains) - losses:+d} |"
            )


def monitor(rows, kept):
    print("\n## 3. Monitor status by method (retained trials)")
    status = defaultdict(Counter)
    for (_, _, method), row in kept.items():
        status[method][row["monitor_status"]] += 1
    for method in GPU:
        print(
            f"  {method}: "
            + ", ".join(f"{s} {status[method][s]}" for s in ("clean", "interference", "unknown"))
        )
    reruns = Counter(r["method"] for r in rows if r["batch"] == "allocation_rerun")
    print("Allocation reruns by method:", dict(reruns))
    rerun_cases = Counter(r["case"] for r in rows if r["batch"] == "allocation_rerun")
    print("  by target:", dict(rerun_cases))


def tts(kept):
    print("\n## 4. Time to solution at the 300 s checkpoint (s); a miss counts as infinite")
    for method in GPU:
        times = [
            float(r["success_seconds"]) if ok(r, "timed_outcome") else float("inf")
            for k, r in kept.items()
            if k[2] == method
        ]
        solved = sorted(t for t in times if t != float("inf"))
        overall = median(times)
        print(
            f"  {method}: solved {len(solved)}/{len(times)}, median over all "
            f"{'> 300' if overall == float('inf') else f'{overall:.1f}'}, median over solved {median(solved):.2f}"
        )


ROUND = re.compile(r"^\s*dcore [\d.]+s \(started [\d.]+s\): .*backbone (\d+), need (-?\d+), pool (\d+)")
ENUM = re.compile(r"pool enum ([\d.]+)s")


def enumeration(roots, kept):
    print("\n## 5. D-core rounds in the Phase 1 logs (full runs)")
    stats = defaultdict(Counter)
    enum_times = defaultdict(list)
    for root in roots:
        for log in Path(root).glob("**/trials/*/seed*/*/stdout.log"):
            method = log.parts[-2]
            if method not in ("dcore", "pt_dcore"):
                continue
            stats[method]["trials"] += 1
            for line in log.open(errors="replace"):
                if match := ENUM.search(line):
                    enum_times[method].append(float(match[1]))
                elif "pool enumeration unavailable" in line:
                    stats[method]["over pool limit"] += 1
                elif "too large for exact clique" in line:
                    stats[method]["pool > 2000 words, reseed"] += 1
                elif "MCQ on host" in line or "settled, GPU pool search skipped" in line:
                    stats[method]["host clique"] += 1
                elif "GPU pool search found it" in line:
                    stats[method]["GPU heuristic completion"] += 1
    for method, counter in stats.items():
        times = sorted(enum_times[method])
        print(
            f"  {method}: {dict(counter)}; enumerations {len(times)}, median {median(times):.3f}s, "
            f"p99 {times[int(0.99 * len(times))]:.3f}s, max {times[-1]:.3f}s"
        )
    sizes = sorted({triple(c) for c, _, _ in kept}, key=lambda t: comb(t[0], t[2]))
    small, large = sizes[0], sizes[-1]
    print(
        f"  word space C(n,w): {comb(small[0], small[2]):,} for A{small} to {comb(large[0], large[2]):,} for A{large}"
    )


def main():
    rows, kept = load()
    groups(kept)
    attribution(kept)
    monitor(rows, kept)
    tts(kept)
    if sys.argv[1:]:
        enumeration(sys.argv[1:], kept)


if __name__ == "__main__":
    main()
