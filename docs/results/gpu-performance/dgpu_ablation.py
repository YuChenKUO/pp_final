#!/usr/bin/env python3
"""GPU pool heuristic ablation: tabu+D-core (dcore_b1m) against the same without the heuristic (-dgpu 0).

Usage: python3 -I docs/results/gpu-performance/dgpu_ablation.py RUN_DIR OUT_CSV
RUN_DIR is a benchmark.py --pairs dcore_b1m:dcore_b1m_dgpu0 output directory. Writes one row per target with
solved seeds per arm, and prints per-group totals, targets that differ, the exact two-sided sign-flip p
over targets, the walk-progress ratio on pairs where neither arm solved, and how each success was reached.
"""

import collections
import csv
import itertools
import json
import statistics
import sys
from pathlib import Path

FULL, ABL = "dcore_b1m", "dcore_b1m_dgpu0"


def signflip(diffs):
    d = [x for x in diffs if x]
    if not d:
        return 1.0
    obs = abs(sum(d))
    hits = sum(
        abs(sum(s * x for s, x in zip(signs, d))) >= obs
        for signs in itertools.product((1, -1), repeat=len(d))
    )
    return hits / 2 ** len(d)


def source(log):
    if "GPU pool search found it" in log:
        return "gpu_heuristic"
    if "completed by difference core" in log:
        return "host_clique"
    return "walks"


def main(run, out_csv):
    run = Path(run)
    records = [json.loads(x) for x in (run / "results.jsonl").read_text().splitlines() if x.strip()]
    pairs = collections.defaultdict(dict)
    for r in records:
        pairs[(r["case"], r["seed"])][r["method"]] = r
    per = collections.defaultdict(lambda: collections.Counter())
    sources = collections.Counter()
    ratios = []
    for (case, seed), arms in sorted(pairs.items()):
        for method, r in arms.items():
            ok = r["status"] == "SUCCESS"
            per[case][method] += ok
            if ok:
                log = (run / "trials" / case / f"seed{seed}" / method / "stdout.log").read_text(
                    errors="replace"
                )
                sources[(method, source(log))] += 1
        a, b = arms[FULL], arms[ABL]
        if a["status"] != "SUCCESS" and b["status"] != "SUCCESS" and a.get("moves") and b.get("moves"):
            ratios.append(b["moves"] / a["moves"])
    rows = []
    for case in sorted(per):
        d, w = case.split("_")[2:4]
        rows.append(
            dict(
                case=case,
                d=d,
                w=w,
                seeds=len([k for k in pairs if k[0] == case]),
                solved_full=per[case][FULL],
                solved_no_heuristic=per[case][ABL],
            )
        )
    with open(out_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for group in sorted({(r["d"], r["w"]) for r in rows}) + ["all"]:
        sel = [r for r in rows if group == "all" or (r["d"], r["w"]) == group]
        diffs = [r["solved_no_heuristic"] - r["solved_full"] for r in sel]
        print(
            f"{group}: targets {len(sel)}, full {sum(r['solved_full'] for r in sel)}, "
            f"no heuristic {sum(r['solved_no_heuristic'] for r in sel)} of {sum(r['seeds'] for r in sel)}; "
            f"targets better/worse without heuristic {sum(x > 0 for x in diffs)}/{sum(x < 0 for x in diffs)}; "
            f"exact sign-flip p {signflip(diffs):.3f}"
        )
    print(
        f"pairs unsolved in both arms: {len(ratios)}, moves ratio (no heuristic / full) median "
        f"{statistics.median(ratios):.2f}, range {min(ratios):.2f}-{max(ratios):.2f}"
    )
    print("success sources:", dict(sources))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
