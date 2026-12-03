#!/usr/bin/env python3
"""Overlap of each target's start code with its feasibility-evidence code (raw coordinates), and the D-core
effects with the near-subset targets (overlap >= 90%) excluded.   python3 -I docs/results/start_overlap.py"""

import collections
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "data/datasets/old_codes"
sys.path.insert(0, str(D))
sys.path.insert(1, str(ROOT / "docs/results"))
import code_formats as cf  # noqa: E402
from ablation_analysis import flip_p  # noqa: E402

cand = {c["sha256"]: c for c in json.load(open(D / "candidates.json")) if c.get("sha256")}
cases = {c["id"]: c for c in json.load(open(D / "phase1_candidates.json"))["cases"]}
rows = [
    r
    for r in csv.DictReader(open(ROOT / "docs/results/pairs-trials.csv"))
    if r["run"] == "pairs6" and r["group"] == "primary107"
]
ov = {}
for cid in sorted({r["case"] for r in rows}):
    c = cases[cid]
    a = set(cf.parse(open(D / c["raw"], "rb").read(), c["n"]))
    b = set(cf.parse(open(D / cand[c["current_sha256"]]["candidate_raw"], "rb").read(), c["n"]))
    ov[cid] = len(a & b) / len(a)
near = {k for k, v in ov.items() if v >= 0.9}
print(
    f"{len(ov)} primary targets: {sum(v < 0.1 for v in ov.values())} below 10% overlap, {len(near)} at least 90%"
)
for plain, dcore in (("gpu_tabu", "dcore_b1m"), ("pt", "pt_dcore_b1m")):
    for name, keep in (
        ("without near-subset", lambda c: c not in near),
        ("near-subset only", lambda c: c in near),
    ):
        diff, solved, targets = collections.defaultdict(int), collections.Counter(), set()
        for r in rows:
            if r["method"] in (plain, dcore) and keep(r["case"]):
                ok = r["status"] == "SUCCESS"
                solved[r["method"]] += ok
                targets.add(r["case"])
                diff[r["case"]] += ok if r["method"] == dcore else -ok
        v = list(diff.values())
        print(
            f"{plain} vs {dcore}, {name}: {len(targets)} targets, {solved[plain]} vs {solved[dcore]}, "
            f"+{sum(x > 0 for x in v)} -{sum(x < 0 for x in v)}, p={flip_p(v):.3g}"
        )
