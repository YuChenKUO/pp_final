#!/usr/bin/env python3
"""Echols (8 independent CPU runs) vs our CPU port of PT+D-core (8 threads) vs the GPU arms, 107 primary targets,
seeds 1-5, 300 s.  python3 docs/results/echols_analysis.py

CPU trials: originals from phase1-echols-rerun-20261129_164906_433108 and phase1-cpu8b1m-S0/S1. Every original whose
interference_status was not "clean" (or whose status was invalid) was rerun once (scratch/rerun_interfered.py,
selection fixed before any rerun); the rerun replaces it whatever its own flag. GPU trials: pairs6 as run
(docs/results/pairs-trials.csv). Exact two-sided sign-flip test on per-target differences (exploratory)."""

import collections
import csv
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "benchmarks/echols/results"
sys.path.insert(0, str(ROOT / "docs/results"))
from ablation_analysis import flip_p  # noqa: E402

ORIG = {
    "echols": [R / "phase1-echols-rerun-20261129_164906_433108"],
    "cpu_pt_dcore_b1m": [R / "phase1-cpu8b1m-S0", R / "phase1-cpu8b1m-S1"],
}
RERUN = {"echols": "rerun-intf-echols8-g*", "cpu_pt_dcore_b1m": "rerun-intf-cpu8b1m-g*"}


def load(dirs):
    out = {}
    for d in dirs:
        for line in open(Path(d) / "results.jsonl"):
            r = json.loads(line)
            out[(r["case"], int(r["seed"]))] = r
    return out


gpu_rows = [
    r
    for r in csv.DictReader(open(ROOT / "docs/results/pairs-trials.csv"))
    if r["run"] == "pairs6" and r["group"] == "primary107"
]
prim = {r["case"] for r in gpu_rows}
arms = {}
for m in ("gpu_tabu", "pt_dcore_b1m"):
    arms[m] = {(r["case"], int(r["seed"])): r["status"] == "SUCCESS" for r in gpu_rows if r["method"] == m}
clean = {}
for m, dirs in ORIG.items():
    orig = load(dirs)
    rer = load(sorted(p for p in glob.glob(str(R / RERUN[m])) if Path(p).is_dir()))
    need = {
        k
        for k, r in orig.items()
        if r.get("interference_status") != "clean" or r["status"] not in ("SUCCESS", "TIMEOUT")
    }
    missing = [k for k in need if k not in rer and k[0] in prim]
    final = {k: rer.get(k, r) if k in need else r for k, r in orig.items() if k[0] in prim}
    arms[m] = {k: r["status"] == "SUCCESS" for k, r in final.items()}
    clean[m] = {k for k, r in final.items() if r.get("interference_status") == "clean"}
    print(f"{m}: {len(final)} trials, {sum(k[0] in prim for k in need)} rerun, {len(missing)} reruns missing")


def show(label, a, b, keys):
    x, y, better, worse, p = compare(a, b, keys)
    print(f"{label}: {x} vs {y}, better {better} worse {worse}, p={p:.2g}")


def compare(a, b, keys):
    d = collections.defaultdict(int)
    for k in keys:
        d[k[0]] += arms[b][k] - arms[a][k]
    v = list(d.values())
    return (
        sum(arms[a][k] for k in keys),
        sum(arms[b][k] for k in keys),
        sum(x > 0 for x in v),
        sum(x < 0 for x in v),
        flip_p(v),
    )


keys = sorted(set.intersection(*(set(v) for v in arms.values())))
print(f"\n{len(keys)} matched trials on {len({k[0] for k in keys})} targets")
for m in ("echols", "cpu_pt_dcore_b1m", "gpu_tabu", "pt_dcore_b1m"):
    print(f"{m}: {sum(arms[m][k] for k in keys)} solved")
for b in ("cpu_pt_dcore_b1m", "gpu_tabu", "pt_dcore_b1m"):
    show(f"echols vs {b}", "echols", b, keys)
ck = [k for k in keys if k in clean["echols"] and k in clean["cpu_pt_dcore_b1m"]]
print(f"\nclean-only ({len(ck)} trials):")
for b in ("cpu_pt_dcore_b1m", "gpu_tabu", "pt_dcore_b1m"):
    show(f"echols vs {b}", "echols", b, ck)
print()
show("same algorithm, CPU port (8 cores) vs GPU PT+D-core", "cpu_pt_dcore_b1m", "pt_dcore_b1m", keys)
