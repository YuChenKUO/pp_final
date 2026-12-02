#!/usr/bin/env python3
"""Paired A1 runs (pairs6, pairs7): collect trials into a CSV, then summarize success.

  python3 docs/results/pairs_analysis.py collect <result-dir>... > docs/results/pairs-trials.csv
  python3 docs/results/pairs_analysis.py docs/results/pairs-trials.csv > docs/results/pairs-summary.md

A pair = two methods run concurrently on the same GPU, target and seed (benchmark.py --pairs).
Only pairs where both arms are valid (SUCCESS or TIMEOUT) enter paired statistics; ERROR trials
(CUDA out of memory on shared GPUs at start-up) are reported and excluded.
"""

import csv
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Targets whose L+1 evidence is tagged "Hu" (our group) in the 2026-11-26 table: reported separately.
HU = {
    f"old233_{t}"
    for t in ("38_8_6 29_8_7 40_8_7 47_8_7 27_8_8 31_8_8 56_10_8 59_10_8 60_10_8 61_10_8").split()
}
HOST = {
    "L": ("Leibniz", "RTX 3090 (shared)"),
    "T": ("Turing", "RTX 3090 (shared)"),
    "m": ("meow1", "RTX 4090 (dedicated)"),
}
FIELDS = [
    "run",
    "slot",
    "host",
    "gpu",
    "case",
    "n",
    "d",
    "w",
    "target",
    "group",
    "method",
    "partner",
    "seed",
    "status",
    "success_seconds",
    "interference",
    "dcore_rounds",
    "completed_by_core",
    "moves_per_second",
    "final_best_cost",
]
VALID = {"SUCCESS", "TIMEOUT"}


def group_of(case, smaller):
    if case not in smaller:
        return "local8"
    return "hu10" if case in HU else "primary107"


def collect(dirs):
    manifest = json.load(open(ROOT / "data/datasets/old_codes/phase1_candidates.json"))["cases"]
    meta = {c["id"]: c for c in manifest}
    smaller = {c["id"] for c in json.load(open(ROOT / "data/datasets/old_codes/smaller_codes.json"))["cases"]}
    # Rerun directories (e.g. pairs6-LAfix-<case>-<method>) are listed after the originals; for each
    # (run, case, seed, pair) the rows from the last directory that has it replace earlier ones.
    keep = {}
    for d in dirs:
        run, slot = Path(d).name.split("-")[:2]
        host, gpu = HOST[slot[0]]
        for line in open(Path(d) / "results.jsonl"):
            r = json.loads(line)
            pair = frozenset((r["method"], r.get("paired_with") or ""))
            key = (run, r["case"], r["seed"], pair)
            if key in keep and keep[key][0] != d:
                keep[key] = (d, [])
            keep.setdefault(key, (d, []))[1].append((run, slot, host, gpu, r))
    w = csv.DictWriter(sys.stdout, FIELDS, lineterminator="\n")
    w.writeheader()
    for _, lst in keep.values():
        for run, slot, host, gpu, r in lst:
            m = meta[r["case"]]
            w.writerow(
                {
                    "run": run,
                    "slot": slot,
                    "host": host,
                    "gpu": gpu,
                    "case": r["case"],
                    "n": m["n"],
                    "d": m["d"],
                    "w": m["w"],
                    "target": r["target"],
                    "group": group_of(r["case"], smaller),
                    "method": r["method"],
                    "partner": r.get("paired_with") or "",
                    "seed": r["seed"],
                    "status": r["status"],
                    "success_seconds": ""
                    if r.get("success_seconds") is None
                    else f"{r['success_seconds']:.3f}",
                    "interference": r.get("interference_status") or "",
                    "dcore_rounds": "" if r.get("dcore_rounds") is None else r["dcore_rounds"],
                    "completed_by_core": ""
                    if r.get("completed_by_core") is None
                    else int(bool(r["completed_by_core"])),
                    "moves_per_second": ""
                    if r.get("moves_per_second") is None
                    else f"{r['moves_per_second']:.4g}",
                    "final_best_cost": "" if r.get("final_best_cost") is None else r["final_best_cost"],
                }
            )


def sign_test(a, b):
    """Exact two-sided binomial test on discordant pairs."""
    n = a + b
    if n == 0:
        return 1.0
    k = min(a, b)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n)


def boot_ci(diffs_by_case, reps=10000, seed=1):
    """95% CI of the mean per-pair success difference, resampling targets."""
    cases = list(diffs_by_case)
    rng = random.Random(seed)
    stats = []
    for _ in range(reps):
        tot = cnt = 0
        for c in (rng.choice(cases) for _ in cases):
            tot += sum(diffs_by_case[c])
            cnt += len(diffs_by_case[c])
        stats.append(tot / cnt)
    stats.sort()
    return stats[int(0.025 * reps)], stats[int(0.975 * reps) - 1]


def summarize(path):
    rows = list(csv.DictReader(open(path)))
    out = print
    out("# Paired A1 runs: pairs6 and pairs7\n")
    out(
        f"Generated by `docs/results/pairs_analysis.py` from `{Path(path).name}`. 300-second trials, seeds 1-5, "
        "D-core = timed `-dcore 10 -clique-budget 1000000`. Each pair ran concurrently on one GPU. "
        "Groups: primary107 = independent evidence, hu10 = evidence from our group, local8 = same-size "
        "targets with local certificates (not in the 117).\n"
    )

    # Coverage
    out("## Coverage\n")
    out("| run | GPUs | method | trials | SUCCESS | TIMEOUT | ERROR | interference |")
    out("|---|---|---|---:|---:|---:|---:|---:|")
    cov = defaultdict(lambda: defaultdict(int))
    gpus = defaultdict(set)
    for r in rows:
        k = (r["run"], r["method"])
        cov[k]["n"] += 1
        cov[k][r["status"]] += 1
        cov[k]["intf"] += r["interference"] == "interference"
        gpus[r["run"]].add(f"{r['host']} {r['slot']}")
    for (run, m), c in sorted(cov.items()):
        out(
            f"| {run} | {', '.join(sorted(gpus[run]))} | {m} | {c['n']} | {c['SUCCESS']} | {c['TIMEOUT']} | "
            f"{c['ERROR']} | {c['intf']} |"
        )
    errs = sorted({(r["run"], r["case"], r["method"]) for r in rows if r["status"] not in VALID})
    if errs:
        out(
            "\nInvalid trials (their pairs are excluded from paired statistics): "
            + ", ".join(f"{c} {m}" for _, c, m in errs)
            + "."
        )

    # Success per method by group and (d,w)
    for run in sorted({r["run"] for r in rows}):
        rr = [r for r in rows if r["run"] == run]
        methods = sorted({r["method"] for r in rr})
        out(f"\n## {run}: solved / valid trials\n")
        out("| group | (d,w) | targets | " + " | ".join(methods) + " |")
        out("|---|---|---:|" + "---:|" * len(methods))
        keys = sorted({(r["group"], int(r["d"]), int(r["w"])) for r in rr})
        for grp in ("primary107", "hu10", "local8"):
            gk = [k for k in keys if k[0] == grp]
            if not gk:
                continue
            for k in gk + [(grp, None, None)]:
                sel = [
                    r
                    for r in rr
                    if r["group"] == grp and (k[1] is None or (int(r["d"]), int(r["w"])) == k[1:])
                ]
                ntar = len({r["case"] for r in sel})
                cells = []
                for m in methods:
                    v = [r for r in sel if r["method"] == m and r["status"] in VALID]
                    cells.append(f"{sum(r['status'] == 'SUCCESS' for r in v)}/{len(v)}")
                label = "**all**" if k[1] is None else f"({k[1]},{k[2]})"
                out(f"| {grp} | {label} | {ntar} | " + " | ".join(cells) + " |")

        # Paired comparisons
        trial = {(r["case"], r["seed"], r["method"]): r for r in rr}
        pairs = sorted(
            {
                tuple(sorted((r["method"], r["partner"]), key=lambda m: ("dcore" in m, m)))
                for r in rr
                if r["partner"]
            }
        )
        out(f"\n## {run}: paired comparisons (A = first, B = second)\n")
        out(
            "Pairs with both arms valid. `A only` / `B only` = discordant pairs; p = exact sign test on "
            "discordant pairs; CI = 95% bootstrap over targets of the mean success difference B - A.\n"
        )
        out("| A | B | group | (d,w) | pairs | both | A only | B only | B - A | 95% CI | p |")
        out("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|")
        for a, b in pairs:
            data = defaultdict(list)  # (group, d, w) -> [(case, sa, sb)]
            for (case, seed, m), ra in trial.items():
                if m != a:
                    continue
                rb = trial.get((case, seed, b))
                if rb is None or ra["status"] not in VALID or rb["status"] not in VALID:
                    continue
                data[(ra["group"], int(ra["d"]), int(ra["w"]))].append(
                    (case, ra["status"] == "SUCCESS", rb["status"] == "SUCCESS")
                )
            for grp in ("primary107", "hu10", "local8"):
                gk = sorted(k for k in data if k[0] == grp)
                if not gk:
                    continue
                for k in gk + [(grp, None, None)]:
                    lst = [x for kk in gk if k[1] is None or kk == k for x in data[kk]]
                    both = sum(sa and sb for _, sa, sb in lst)
                    ao = sum(sa and not sb for _, sa, sb in lst)
                    bo = sum(sb and not sa for _, sa, sb in lst)
                    by_case = defaultdict(list)
                    for c, sa, sb in lst:
                        by_case[c].append(int(sb) - int(sa))
                    ci = "[{:+.3f}, {:+.3f}]".format(*boot_ci(by_case)) if len(by_case) > 1 else "—"
                    label = "**all**" if k[1] is None else f"({k[1]},{k[2]})"
                    out(
                        f"| {a} | {b} | {grp} | {label} | {len(lst)} | {both} | {ao} | {bo} | "
                        f"{(bo - ao) / len(lst):+.3f} | {ci} | {sign_test(ao, bo):.3g} |"
                    )


if __name__ == "__main__":
    if sys.argv[1] == "collect":
        collect(sys.argv[2:])
    else:
        summarize(sys.argv[1])
