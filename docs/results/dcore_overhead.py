"""Measure D-core wall-clock overhead in Phase 1 from the per-trial stdout logs.

Usage: python3 dcore_overhead.py LOG_ROOT [LOG_ROOT ...]

Each LOG_ROOT is searched for trials/<case>/seed<k>/<method>/stdout.log. The teammate logs are
only in git: git archive 392ddad benchmarks/echols/results/phase1-checkpoints-teammate.jvlETd | tar -x
Trials are joined to phase1-trials.csv on (case, seed, method) within the local or teammate batch.
The 41 allocation reruns have no logs here and are left out.

Phase 1 ran with -deterministic, where each D-core round blocks the walks from its start to its
result. A round's cost is the span "dcore END (started START)", clipped to the first 300 seconds.
"""

import csv
import re
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

LIMIT = 300.0
PROGRESS = re.compile(r"^\s*t=(\d+)\s+best cost=\d+\s+([\d.]+)s")
ROUND = re.compile(r"^\s*dcore ([\d.]+)s \(started ([\d.]+)s\)")
RESULT = re.compile(r"^RESULT found=(\d).*moves=(\d+) secs=([\d.]+)")
PAIRS = (("gpu_tabu", "dcore"), ("pt", "pt_dcore"))


def parse(log):
    steps, blocked, rounds, spans = 0, 0.0, 0, []
    for line in log.open(errors="replace"):
        if match := PROGRESS.match(line):
            if float(match[2]) <= LIMIT:
                steps = int(match[1])
        elif match := ROUND.match(line):
            end, start = float(match[1]), float(match[2])
            if start < LIMIT:
                rounds += 1
                spans.append(end - start)
                blocked += min(end, LIMIT) - start
        elif match := RESULT.match(line):
            if float(match[3]) <= LIMIT:
                steps = int(match[2])
    return {"steps_300s": steps, "rounds_300s": rounds, "blocked_300s": blocked, "spans": spans}


def main():
    trials_csv = Path(__file__).with_name("phase1-trials.csv")
    rows = {}
    with trials_csv.open(newline="") as source:
        for row in csv.DictReader(source):
            if row["batch"] in ("local", "teammate"):
                rows[(row["case"], row["seed"], row["method"])] = row
    data = {}
    for root in sys.argv[1:]:
        for log in Path(root).glob("**/trials/*/seed*/*/stdout.log"):
            key = (log.parts[-4], log.parts[-3].removeprefix("seed"), log.parts[-2])
            if key in rows:
                data[key] = {
                    **parse(log),
                    "timed": rows[key]["timed_outcome"] == "SUCCESS",
                    "batch": rows[key]["batch"],
                }
    print(
        f"matched logs: {len(data)} of {len(rows)} local/teammate trials "
        f"({sum(d['batch'] == 'teammate' for d in data.values())} teammate)"
    )

    out = trials_csv.with_name("phase1-dcore-overhead.csv")
    with out.open("w", newline="") as sink:
        writer = csv.writer(sink)
        writer.writerow(
            [
                "case",
                "seed",
                "method",
                "batch",
                "timed_success",
                "steps_300s",
                "dcore_rounds_300s",
                "dcore_blocked_300s",
            ]
        )
        for (case, seed, method), d in sorted(data.items()):
            writer.writerow(
                [
                    case,
                    seed,
                    method,
                    d["batch"],
                    int(d["timed"]),
                    d["steps_300s"],
                    d["rounds_300s"],
                    f"{d['blocked_300s']:.2f}",
                ]
            )

    def quartiles(values):
        q = sorted(values)
        return f"median {median(q):.3f} (IQR {q[len(q) // 4]:.3f}-{q[3 * len(q) // 4]:.3f}, n={len(q)})"

    for base, dcore in PAIRS:
        print(f"\n{base} -> {dcore}")
        by_pair = defaultdict(dict)
        for (case, seed, method), d in data.items():
            by_pair[(case, seed)][method] = d
        both = [v for v in by_pair.values() if base in v and dcore in v]
        unsolved = [
            v for v in both if not v[base]["timed"] and not v[dcore]["timed"] and v[base]["steps_300s"]
        ]
        print(
            "  steps at 300 s, D-core / plain, both unsolved:",
            quartiles([v[dcore]["steps_300s"] / v[base]["steps_300s"] for v in unsolved]),
        )
        runs = [v[dcore] for v in both if not v[dcore]["timed"]]
        print(
            "  D-core share of first 300 s, unsolved D-core trials:",
            quartiles([d["blocked_300s"] / LIMIT for d in runs]),
        )
        spans = [s for d in runs for s in d["spans"]]
        long = [s for s in spans if s > 5]
        print(
            f"  rounds over 5 s: {len(long)}/{len(spans)}, "
            f"{sum(long) / sum(spans):.1%} of D-core round time, median {median(long):.1f} s"
        )


if __name__ == "__main__":
    main()
