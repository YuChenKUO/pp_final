#!/usr/bin/env python3
"""CPU strong scaling of cwsa_cpu (same algorithm as the GPU engines) on one 2x36-core Xeon node.
Fixed problem: 144 walks, the 12 stratified throughput targets at M = best known + 1, tabu and PT.
Threads pinned to physical cores, filling socket 0 first (0-35, then 36-71)
144 = all SMT siblings.
Rate = steady state from two fixed-work runs (I and 4I moves per walk), as in the GPU round-4 method."""

import csv
import json
import math
import os
import subprocess
import time
from pathlib import Path

H = Path(__file__).resolve().parent
BIN = H / "cwsa_cpu"
WALKS = 144
THREADS = [1, 2, 4, 8, 16, 24, 36, 48, 72, 144]
ENGINES = {"tabu": ["-tabu", "-restart", "20000"], "pt": ["-pt", "0.3", "3.0"]}
REPS = 2
T1 = 3.0  # target seconds of the short run (long run = 4x)


def cpus(t):
    if t <= 72:
        return ",".join(map(str, range(t)))
    return "0-143"


def run(c, eng, t, seed, iters):
    cmd = [
        "taskset",
        "-c",
        cpus(t),
        str(BIN),
        str(c["n"]),
        str(c["d"]),
        str(c["w"]),
        str(c["M"]),
        "-init",
        str(H / "inputs" / f"{c['id']}.txt"),
        "-keep",
        str(c["initial"]),
        "-walks",
        str(WALKS),
        "-threads",
        str(t),
        *ENGINES[eng],
        "-seed",
        str(seed),
        "-iters",
        str(iters),
        "-o",
        "/dev/null",
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=7200).stdout
    for line in reversed(out.splitlines()):
        if line.startswith("RESULT"):
            return dict(tok.split("=", 1) for tok in line.split()[1:] if "=" in tok)
    return {}


def main():
    cases = json.load(open(H / "cases.json"))
    outp = H / "cpu-scaling.csv"
    new = not outp.exists()
    f = open(outp, "a", newline="")
    w = csv.writer(f)
    if new:
        w.writerow(
            [
                "case",
                "M",
                "engine",
                "threads",
                "rep",
                "iters1",
                "iters2",
                "secs1",
                "secs2",
                "steady_total_per_s",
                "loadavg_before",
                "ok",
            ]
        )
        f.flush()
    for c in cases:
        for eng in ENGINES:
            for t in THREADS:
                cal = run(c, eng, t, 1, 2000)
                if not cal or float(cal.get("secs", 0) or 0) <= 0:
                    w.writerow([c["id"], c["M"], eng, t, 0, "", "", "", "", "", "", 0])
                    f.flush()
                    continue
                rate = int(cal["moves"]) / float(cal["secs"])  # moves per walk per second
                i1 = max(2000, math.ceil(rate * T1 / 2000) * 2000)
                i2 = 4 * i1
                for rep in range(1, REPS + 1):
                    load = os.getloadavg()[0]
                    r1 = run(c, eng, t, rep, i1)
                    r2 = run(c, eng, t, rep, i2)
                    m1, s1 = int(r1.get("moves", 0)), float(r1.get("secs", 0) or 0)
                    m2, s2 = int(r2.get("moves", 0)), float(r2.get("secs", 0) or 0)
                    ok = (
                        m1 == i1
                        and m2 == i2
                        and s2 > s1
                        and not int(r1.get("found", 0))
                        and not int(r2.get("found", 0))
                    )
                    tot = WALKS * (m2 - m1) / (s2 - s1) if ok else ""
                    w.writerow(
                        [
                            c["id"],
                            c["M"],
                            eng,
                            t,
                            rep,
                            i1,
                            i2,
                            s1,
                            s2,
                            f"{tot:.6g}" if tot else "",
                            f"{load:.2f}",
                            int(ok),
                        ]
                    )
                    f.flush()
                    print(
                        time.strftime("%H:%M"),
                        c["id"],
                        eng,
                        t,
                        rep,
                        f"{tot:.4g}" if tot else "INVALID",
                        f"load {load:.1f}",
                        flush=True,
                    )


if __name__ == "__main__":
    main()
