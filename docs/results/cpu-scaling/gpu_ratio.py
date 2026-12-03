#!/usr/bin/env python3
"""GPU-to-CPU throughput ratio per target, then median and range over the 12 throughput targets.

GPU: gpu-performance/gpu-cpu-port.csv (gpu_default_per_s, one RTX 4090, 2,048 walks).
CPU: cpu-scaling.csv (Xeon Platinum 8352V, 144 walks, mean over repeats and hosts ws3/ws6).
    python3 docs/results/cpu-scaling/gpu_ratio.py
"""

import collections
import csv
import statistics as st
from pathlib import Path

D = Path(__file__).resolve().parents[1]
gpu = {
    (r["case"], r["engine"]): float(r["gpu_default_per_s"])
    for r in csv.DictReader(open(D / "gpu-performance/gpu-cpu-port.csv"))
}
cpu = collections.defaultdict(list)
for r in csv.DictReader(open(D / "cpu-scaling/cpu-scaling.csv")):
    if r["ok"] == "1":
        cpu[(r["case"], r["engine"], int(r["threads"]))].append(float(r["steady_total_per_s"]))
cases = sorted({k[0] for k in cpu})
for e in ("tabu", "pt"):
    for t in (16, 72):
        rs = [gpu[(c, e)] / st.mean(cpu[(c, e, t)]) for c in cases]
        print(f"{e} vs {t} cores: n={len(rs)}, median {st.median(rs):.1f}, range {min(rs):.1f}-{max(rs):.1f}")
