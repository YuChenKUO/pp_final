#!/usr/bin/env python3
"""Summarise round 4 (run_round4.py) and the Nsight Compute run (ncu_round4.sh) into CSV tables.

Usage: python3 -I docs/results/gpu-performance/make_report_round4.py ROUND4_DIR NCU_DIR OUT_DIR
Writes OUT_DIR/gpu-kernel-breakdown.csv (k), gpu-plain-rates.csv (q), gpu-dcore-pause.csv (a),
gpu-cpu-port.csv (c) and gpu-ncu.csv (one row per profiled kernel). NCU_DIR holds the CSV files that
`ncu --import X.ncu-repz --csv --page details` produces for each report.
Rows with ok!=1 or foreign!=0 are left out of the k and c summaries and counted in n_invalid.
"""

import collections
import csv
import glob
import json
import os
import statistics as st
import sys
from pathlib import Path

R4, NCU, OUT = map(Path, sys.argv[1:4])
HERE = Path(__file__).resolve().parent
SEL = {s["id"]: s for s in json.loads((HERE / "strat/selection23.json").read_text())["cases"]}


def write(name, rows):
    with (OUT / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def default_pt(M):
    return "-ptk 0" if M < 1024 else "-ptk 2 -ptb 128" if M < 2048 else "-ptk 2 -ptb 256"


# k: kernel breakdown and variants
g, bad = collections.defaultdict(list), collections.Counter()
for r in csv.DictReader((R4 / "k.csv").open()):
    key = (r["case"], int(r["M"]), r["engine"], r["config"])
    if r["ok"] == "1" and r["foreign"] == "0":
        g[key].append(float(r["steady_total_per_s"]))
    else:
        bad[key] += 1
rows = []
for key in sorted(set(g) | set(bad), key=lambda k: (k[1], k[2], k[3])):
    v = g.get(key, [])
    s = SEL[key[0]]
    rows.append(
        dict(
            case=key[0],
            d=s["d"],
            w=s["w"],
            M=key[1],
            engine=key[2],
            config=key[3],
            is_default=int(key[3] == ("default" if key[2] == "tabu" else default_pt(key[1]))),
            n_valid=len(v),
            n_invalid=bad[key],
            mean_per_s=f"{st.mean(v):.5g}" if v else "",
            sd_per_s=f"{st.stdev(v):.3g}" if len(v) > 1 else "",
            cv_pct=f"{st.stdev(v) / st.mean(v) * 100:.2f}" if len(v) > 1 else "",
        )
    )
write("gpu-kernel-breakdown.csv", rows)
gpu = {(r["case"], r["engine"]): float(r["mean_per_s"]) for r in rows if r["is_default"] and r["mean_per_s"]}

# q: plain engines
write("gpu-plain-rates.csv", list(csv.DictReader((R4 / "q.csv").open())))

# a: asynchronous D-core under nsys
keep = [
    "case",
    "stratum",
    "M",
    "engine",
    "seed",
    "wall_s",
    "cuda_span_s",
    "gpu_busy_s",
    "gpu_idle_s",
    "walk_kernel_s",
    "scan_kernel_s",
    "pool_kernel_s",
    "memcpy_s",
    "init_s",
    "pause_share",
    "walk_kernel_share",
    "found",
    "solver_secs",
    "dcore_rounds",
    "completed_by_core",
    "completed_gpu_heuristic",
    "stage_s",
    "quick_s",
    "gpu_heuristic_rounds",
    "backbone_dead",
    "clique_budget_hits",
    "pool_too_large",
    "enum_unavailable",
    "foreign",
]
arows = []
for r in csv.DictReader((R4 / "a.csv").open()):
    s = SEL[r["case"]]
    arows.append(dict({k: r[k] for k in keep}, d=s["d"], w=s["w"]))
write("gpu-dcore-pause.csv", arows)

# c: CPU port, with the GPU default rate of the same instance for the ratio
c, cbad = collections.defaultdict(list), collections.Counter()
for r in csv.DictReader((R4 / "c.csv").open()):
    key = (r["case"], int(r["M"]), r["engine"], int(r["threads"]), r["cpus"])
    if r["ok"] == "1":
        c[key].append(float(r["steady_total_per_s"]))
    else:
        cbad[key] += 1
crows = []
for key in sorted(set(c) | set(cbad), key=lambda k: (k[1], k[2], k[3])):
    v = c.get(key, [])
    g_rate = gpu.get((key[0], key[2]))
    crows.append(
        dict(
            case=key[0],
            M=key[1],
            engine=key[2],
            threads=key[3],
            cpus=key[4],
            walks=32,
            n_valid=len(v),
            n_invalid=cbad[key],
            mean_per_s=f"{st.mean(v):.5g}" if v else "",
            gpu_default_per_s=f"{g_rate:.5g}" if g_rate else "",
            gpu_over_cpu=f"{g_rate / st.mean(v):.1f}" if v and g_rate else "",
        )
    )
write("gpu-cpu-port.csv", crows)

# ncu
WANT = {
    "Compute (SM) Throughput": "sm_throughput_pct",
    "Memory Throughput": "memory_throughput_pct",
    "DRAM Throughput": "dram_throughput_pct",
    "L1/TEX Cache Throughput": "l1_throughput_pct",
    "L2 Cache Throughput": "l2_throughput_pct",
    "L1/TEX Hit Rate": "l1_hit_pct",
    "L2 Hit Rate": "l2_hit_pct",
    "Duration": "duration",
    "Executed Ipc Active": "ipc_active",
    "Issue Slots Busy": "issue_slots_busy_pct",
    "No Eligible": "no_eligible_pct",
    "Warp Cycles Per Issued Instruction": "warp_cycles_per_issue",
    "Theoretical Occupancy": "theoretical_occupancy_pct",
    "Achieved Occupancy": "achieved_occupancy_pct",
    "Block Limit Registers": "block_limit_registers",
    "Block Limit Shared Mem": "block_limit_shared_mem",
    "Block Limit Warps": "block_limit_warps",
    "Registers Per Thread": "registers_per_thread",
    "Dynamic Shared Memory Per Block": "dynamic_smem_per_block",
    "Block Size": "block_size",
    "Grid Size": "grid_size",
    "SM Active Cycles": "sm_active_cycles",
    "Elapsed Cycles": "elapsed_cycles",
}
nrows = []
for path in sorted(glob.glob(str(NCU / "*.csv"))):
    name = os.path.basename(path)[:-4]
    cid = "_".join(name.split("_")[:4])
    profile = name[len(cid) + 1 :]
    per = collections.OrderedDict()
    for r in csv.DictReader(open(path)):
        kernel = r["Kernel Name"].split("(")[0].replace("void ", "")
        m = per.setdefault((r["ID"], kernel), {})
        col = WANT.get(r["Metric Name"])
        if col and col not in m:
            unit = r["Metric Unit"]
            m[col] = r["Metric Value"].replace(",", "") + (
                "" if unit in ("%", "", "cycle", "block", "inst/cycle", "register/thread") else f" {unit}"
            )
    s = SEL[cid]
    for (launch, kernel), m in per.items():
        if "sm_active_cycles" in m and "elapsed_cycles" in m:
            m["sm_active_over_elapsed"] = f"{float(m['sm_active_cycles']) / float(m['elapsed_cycles']):.3f}"
        nrows.append(
            dict(
                case=cid,
                d=s["d"],
                w=s["w"],
                M=s["throughput_M"] if "scan_pool" not in profile else s["phase1_target"],
                profile=profile,
                launch=launch,
                kernel=kernel,
                **m,
            )
        )
fields = ["case", "d", "w", "M", "profile", "launch", "kernel"] + list(
    dict.fromkeys(list(WANT.values()) + ["sm_active_over_elapsed"])
)
with (OUT / "gpu-ncu.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(nrows)
print("wrote", len(rows), len(arows), len(crows), len(nrows))
