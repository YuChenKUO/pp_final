#!/usr/bin/env python3
"""Summarise benchmarks/push_policy/results/rep*/<arm>: per arm, attempts, wins, entries improved,
total size gained over the table, wins per GPU hour, which component produced each win, and how often
the GPU was shared with another user's process.

Usage: python3 -I benchmarks/push_policy/summarize.py
"""

import collections
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    table = {}
    for line in open(ROOT / "data/seeds/live/table.tsv"):
        n, d, w, lb, *_ = line.split("\t")
        table[f"{n}.{d}.{w}"] = int(lb)
    entries = (HERE / "entries.txt").read_text().split()
    print(
        "rep\tarm\tattempts\twins\tentries_improved\tgain\tgpu_h\twins_per_gpu_h\tshared_frac\tcomponents\tmethods"
    )
    for rep in sorted((HERE / "results").glob("rep*")):
        for arm in ("thompson", "cycle"):
            tsv = rep / arm / "logs/attempts.tsv"
            if not tsv.exists():
                continue
            lines = tsv.read_text().splitlines()
            cols = lines[0].split("\t")
            rows = [dict(zip(cols, x.split("\t"))) for x in lines[1:]]
            wins = [r for r in rows if r["result"] == "WIN"]
            secs = sum(float(r["elapsed"]) for r in rows)
            shared = sum(1 for r in rows if r["gpu_others0"] not in ("", "0")) / max(1, len(rows))
            gain, improved = 0, 0
            for e in entries:
                ms = [
                    int(m[1])
                    for f in (rep / arm / "found").glob(f"a{e}.*")
                    if (m := re.fullmatch(rf"a{re.escape(e)}\.(\d+)", f.name))
                ]
                g = max(ms, default=table[e]) - table[e]
                gain += max(0, g)
                improved += g > 0
            comp = collections.Counter(r["component"] for r in wins)
            meth = collections.Counter(f"{r['method']}:{r['result'][0]}" for r in rows)
            print(
                f"{rep.name}\t{arm}\t{len(rows)}\t{len(wins)}\t{improved}\t{gain}\t{secs / 3600:.2f}\t"
                f"{len(wins) / max(1e-9, secs / 3600):.1f}\t{shared:.2f}\t{dict(comp)}\t{dict(sorted(meth.items()))}"
            )


if __name__ == "__main__":
    main()
