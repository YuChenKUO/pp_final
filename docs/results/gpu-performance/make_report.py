#!/usr/bin/env python3
"""Summarise a run_all.py output directory (and optionally a run_strat.py one) into CSV tables and a Markdown report.

Usage: python3 -I docs/results/gpu-performance/make_report.py RUN_DIR OUT_DIR [STRAT_DIR]
Writes OUT_DIR/gpu-*.csv and OUT_DIR/gpu-performance.md (tables only; prose is added by hand).
Rows with ok!=1 or foreign!=0 are excluded from medians and counted in the n_invalid column.
"""

import collections
import csv
import json
import statistics as st
import sys
from pathlib import Path

RUN, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)


def read(name):
    p = RUN / f"{name}.csv"
    return list(csv.DictReader(p.open())) if p.exists() else []


def write(name, fields, rows):
    with (OUT / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def steady_summary(rows):
    g, bad = collections.defaultdict(list), collections.Counter()
    for r in rows:
        k = (r["case"], int(r["M"]), r["engine"], r["config"], int(r["walks"]))
        if r["ok"] == "1" and r["foreign"] == "0":
            g[k].append((float(r["steady_total_per_s"]), int(r["peak_mem_mib"] or 0)))
        else:
            bad[k] += 1
    out = []
    for k in sorted(set(g) | set(bad), key=lambda k: (k[1], k[2], k[3], k[4])):
        v = g.get(k, [])
        rates = [x for x, _ in v]
        med = st.median(rates) if rates else None
        out.append(
            dict(
                case=k[0],
                M=k[1],
                engine=k[2],
                config=k[3],
                walks=k[4],
                n_valid=len(v),
                n_invalid=bad[k],
                median_total_per_s=f"{med:.4g}" if med else "",
                median_per_walk_per_s=f"{med / k[4]:.4g}" if med else "",
                spread_pct=f"{(max(rates) - min(rates)) / med * 100:.2f}" if med else "",
                peak_mem_mib=max(m for _, m in v) if v else "",
            )
        )
    return out


SF = [
    "case",
    "M",
    "engine",
    "config",
    "walks",
    "n_valid",
    "n_invalid",
    "median_total_per_s",
    "median_per_walk_per_s",
    "spread_pct",
    "peak_mem_mib",
]
m1t = read("m1t")
thr = steady_summary(read("m1") + [r for r in m1t if r["config"] == "default"])
# At M=12649 tabu solved during measurement; the M=12663 rerun (m1t) replaces those rows.
thr = [r for r in thr if not (r["engine"] == "tabu" and r["M"] == 12649)]
write("gpu-throughput.csv", SF, thr)
var = steady_summary(read("m2") + [r for r in m1t if r["config"] != "default"])
var = [r for r in var if not (r["engine"] == "tabu" and r["M"] == 12649)]
write("gpu-kernel-variants.csv", SF, var)

m3 = read("m3")
write("gpu-method-cost.csv", list(m3[0]), m3)

g = collections.defaultdict(list)
for r in read("m4"):
    if r["foreign"] == "0":
        g[(r["case"], int(r["M"]), r["config"], int(r["jobs"]))].append(r)
m4 = []
for k in sorted(g):
    v = g[k]
    agg = [float(r["aggregate_moves_per_s"]) for r in v]
    m4.append(
        dict(
            case=k[0],
            M=k[1],
            config=k[2],
            jobs=k[3],
            n=len(v),
            median_aggregate_moves_per_s=f"{st.median(agg):.4g}",
            median_gpu_util_pct=st.median(float(r["mean_util"]) for r in v),
            runs_with_solution=sum(r["ok"] != "1" for r in v),
            peak_mem_mib=max(int(r["peak_mem_mib"]) for r in v),
        )
    )
write("gpu-jobs-per-gpu.csv", list(m4[0]), m4)

m5 = read("m5")
write("gpu-nsys-stages.csv", list(m5[0]), m5)

g = collections.defaultdict(list)
for r in read("m6"):
    g[(r["case"], int(r["M"]), r["method"])].append(r)
m6 = []
for k, v in sorted(g.items(), key=lambda kv: kv[0][1]):
    ratio = [float(r["max_over_mean"]) for r in v]
    m6.append(
        dict(
            case=k[0],
            M=k[1],
            method=k[2],
            enumerations=len(v),
            median_backbone=st.median(int(r["backbone"]) for r in v),
            candidate_words=v[0]["total_words"],
            blocks=v[0]["blocks"],
            median_max_over_mean=f"{st.median(ratio):.3f}",
            min_ratio=f"{min(ratio):.3f}",
            max_ratio=f"{max(ratio):.3f}",
            blocks_with_zero_work_any=int(any(r["min"] == "0" for r in v)),
        )
    )
write("gpu-pool-scan-balance.csv", list(m6[0]), m6)

rows = []
for d in sorted(RUN.glob("m1b_pilot_walks*"), key=lambda p: int(p.name.split("walks")[1])):
    walks = int(d.name.split("walks")[1])
    rs = [json.loads(x) for x in (d / "results.jsonl").read_text().splitlines() if x.strip()]
    for m in ["gpu_tabu", "dcore", "pt", "pt_dcore"]:
        x = [r for r in rs if r["method"] == m]
        rows.append(
            dict(
                walks=walks,
                method=m,
                trials=len(x),
                successes=sum(r["status"] == "SUCCESS" for r in x),
                clean=sum(r.get("interference_status") == "clean" for r in x),
                solved_cases=len({r["case"] for r in x if r["status"] == "SUCCESS"}),
            )
        )
write("gpu-walks-success.csv", list(rows[0]), rows)
print("wrote", *sorted(p.name for p in OUT.glob("gpu-*.csv")))


# ---- stratified 12-instance run (run_strat.py output), when given as a third argument
if len(sys.argv) > 3:
    S = Path(sys.argv[3])
    sel = {
        s["id"]: s for s in json.loads((Path(__file__).parent / "strat/selection.json").read_text())["cases"]
    }
    write("gpu-strat-selection.csv", list(next(iter(sel.values()))), list(sel.values()))

    def sread(name):
        return list(csv.DictReader((S / f"{name}.csv").open()))

    write("gpu-strat-throughput.csv", SF, steady_summary(sread("s1")))
    write("gpu-strat-kernel-variants.csv", SF, steady_summary(sread("s2")))
    s3 = sread("s3")
    write("gpu-strat-method-cost.csv", list(s3[0]), s3)
    s4 = sread("s4")
    write("gpu-strat-dcore-overlap.csv", list(s4[0]), s4)
    s5 = sread("s5")
    write("gpu-strat-nsys-stages.csv", list(s5[0]), s5)
    g = collections.defaultdict(list)
    for r in sread("s6"):
        g[(r["case"], int(r["M"]))].append(r)
    rows6 = []
    for k, v in g.items():
        ratio = [float(r["max_over_mean"]) for r in v]
        rows6.append(
            dict(
                case=k[0],
                M=k[1],
                method="pt_dcore",
                enumerations=len(v),
                median_backbone=st.median(int(r["backbone"]) for r in v),
                candidate_words=v[0]["total_words"],
                blocks=v[0]["blocks"],
                median_max_over_mean=f"{st.median(ratio):.3f}",
                min_ratio=f"{min(ratio):.3f}",
                max_ratio=f"{max(ratio):.3f}",
                blocks_with_zero_work_any=int(any(r["min"] == "0" for r in v)),
            )
        )
    write("gpu-strat-pool-scan-balance.csv", list(rows6[0]), rows6)
    rows7 = []
    for walks in (512, 2048, 8192):
        rs = [
            json.loads(x)
            for x in (S / f"s7_walks{walks}/results.jsonl").read_text().splitlines()
            if x.strip()
        ]
        for m in ("pt", "pt_dcore"):
            x = [r for r in rs if r["method"] == m]
            for cid in sel:
                y = [r for r in x if r["case"] == cid]
                rows7.append(
                    dict(
                        walks=walks,
                        method=m,
                        case=cid,
                        trials=len(y),
                        successes=sum(r["status"] == "SUCCESS" for r in y),
                        clean=sum(r.get("interference_status") == "clean" for r in y),
                    )
                )
    write("gpu-strat-walks-success.csv", list(rows7[0]), rows7)
    print("wrote strat tables")
