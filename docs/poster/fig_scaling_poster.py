#!/usr/bin/env python3
"""Poster variant of docs/results/scaling_figure.py (sans-serif, larger text, poster colours).
Figure fig_scaling.pdf: (a) CPU strong scaling of cwsa_cpu on a 2x36-core Xeon Platinum 8352V (ws6,
docs/results/cpu-scaling/: 7 targets on ws6, the other 5 on ws3, the same model; column host);
(b) GPU total throughput versus walk count on an RTX 4090 (gpu-performance/gpu-strat-throughput.csv).
Lines: median over targets; bands: min-max.   python3 docs/poster/fig_scaling_poster.py"""

import collections
import csv
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = Path(__file__).resolve().parent.parent / "results"
COL = {"tabu": "#1447E6", "pt": "#8a8a8a"}
MARK = {"tabu": "o", "pt": "s"}
NAME = {"tabu": "Tabu", "pt": "PT"}
INK, INK2, GRID = "#1a1a1a", "#6b6b6b", "#e3e3e3"

plt.rcParams.update(
    {
        "font.size": 8,
        "font.family": "sans-serif",
        "axes.edgecolor": INK2,
        "axes.linewidth": 0.6,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.labelcolor": INK,
        "pdf.fonttype": 42,
    }
)

rate = collections.defaultdict(list)
for x in csv.DictReader(open(D / "cpu-scaling/cpu-scaling.csv")):
    if x["ok"] == "1":
        rate[(x["case"], x["engine"], int(x["threads"]))].append(float(x["steady_total_per_s"]))
T = [1, 2, 4, 8, 16, 24, 36, 48, 72]
complete = {(c, e) for (c, e, t) in rate if all((c, e, u) in rate for u in T + [144])}

gpu = collections.defaultdict(dict)
for x in csv.DictReader(open(D / "gpu-performance/gpu-strat-throughput.csv")):
    if x["median_total_per_s"]:
        gpu[(x["case"], x["engine"])][int(x["walks"])] = float(x["median_total_per_s"])
W = [256, 1024, 2048, 4096, 16384]

fig, (a, b) = plt.subplots(1, 2, figsize=(3.35, 1.75), constrained_layout=True)
for ax in (a, b):
    ax.grid(True, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

a.plot([1, 72], [1, 72], ls=(0, (3, 2)), color=INK2, lw=0.8)
a.text(60, 68, "ideal", color=INK2, fontsize=7, ha="right")
for e in ("tabu", "pt"):
    cs = sorted(c for c, ee in complete if ee == e)
    sp = {t: [st.mean(rate[(c, e, t)]) / st.mean(rate[(c, e, 1)]) for c in cs] for t in T + [144]}
    med = [st.median(sp[t]) for t in T]
    a.fill_between(T, [min(sp[t]) for t in T], [max(sp[t]) for t in T], color=COL[e], alpha=0.15, lw=0)
    a.plot(T, med, color=COL[e], lw=1.5, marker=MARK[e], ms=3, label=NAME[e])
    a.plot([72], [st.median(sp[144])], marker=MARK[e], ms=4, mfc="white", mec=COL[e], mew=1, ls="none")
a.set_xlim(0, 76)
a.set_ylim(0, 76)
a.set_xticks([1, 16, 36, 72])
a.set_yticks([1, 16, 36, 72])
a.set_xlabel("CPU cores")
a.set_ylabel("Speedup over 1 core")
a.set_title("(a) CPU port (Xeon)", fontsize=8, color=INK)
a.legend(frameon=False, loc=(0.02, 0.62), fontsize=7, handlelength=1.5)

for e in ("tabu", "pt"):
    fr = {w: [v[w] / max(v.values()) for (c, ee), v in gpu.items() if ee == e and w in v] for w in W}
    b.fill_between(W, [min(fr[w]) for w in W], [max(fr[w]) for w in W], color=COL[e], alpha=0.15, lw=0)
    b.plot(W, [st.median(fr[w]) for w in W], color=COL[e], lw=1.5, marker=MARK[e], ms=3, label=NAME[e])
b.axvline(2048, color=INK2, lw=0.8, ls=(0, (3, 2)))
b.text(2048 * 1.1, 0.05, "2,048", color=INK2, fontsize=7)
b.set_xscale("log", base=2)
b.set_xticks(W)
b.set_xticklabels(["256", "1K", "2K", "4K", "16K"])
b.set_ylim(0, 1.05)
b.set_xlabel("GPU walks")
b.set_ylabel("Share of best throughput")
b.set_title("(b) GPU, RTX 4090", fontsize=8, color=INK)
fig.savefig(Path(__file__).resolve().parent / "fig_scaling_poster.pdf")
