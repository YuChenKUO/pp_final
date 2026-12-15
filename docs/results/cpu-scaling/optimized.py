#!/usr/bin/env python3
"""Camera-ready B3: the optimized CPU port on the same 2x36-core Xeon Platinum 8352V as scaling.py.

Same fixed problem and method as scaling.py (144 walks, the 12 throughput targets, steady-state rate from
two fixed-work runs of I and 4I moves per walk, threads on physical cores, socket 0 first), for these
configurations, all measured in the same session so the ratios share conditions:
  tabu          loop scan, threads take walks dynamically (the paper's port)
  tabu_slice    -slice: 64-entry bit-sliced move evaluation
  tabu_opt      -slice -numa: also pinned workers with fixed walk blocks (first touch on their socket)
  pt            the paper's PT port
  pt_numa       -numa
Threads: 16 and 72.

  python3 docs/results/cpu-scaling/optimized.py BIN CODES_DIR OUT_CSV
BIN is bin/cwsa_cpu built from this commit; CODES_DIR is data/datasets/old_codes/codes.
"""

import csv
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

H = Path(__file__).resolve().parent
WALKS = 144
THREADS = [16, 72]
CONFIGS = {
    "tabu": ["-tabu", "-restart", "20000"],
    "tabu_slice": ["-tabu", "-restart", "20000", "-slice"],
    "tabu_opt": ["-tabu", "-restart", "20000", "-slice", "-numa"],
    "pt": ["-pt", "0.3", "3.0"],
    "pt_numa": ["-pt", "0.3", "3.0", "-numa"],
}
REPS = 2
T1 = 3.0  # target seconds of the short run (long run = 4x)


def run(binary, codes, c, cfg, t, seed, iters):
    cmd = ["taskset", "-c", ",".join(map(str, range(t))), binary, str(c["n"]), str(c["d"]), str(c["w"]),
           str(c["M"]), "-init", str(Path(codes) / f"{c['id']}.txt"), "-keep", str(c["initial"]),
           "-walks", str(WALKS), "-threads", str(t), *CONFIGS[cfg], "-seed", str(seed), "-iters", str(iters),
           "-o", "/dev/null"]  # fmt: skip
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=7200).stdout
    for line in reversed(out.splitlines()):
        if line.startswith("RESULT"):
            return dict(tok.split("=", 1) for tok in line.split()[1:] if "=" in tok)
    return {}


def main(binary, codes, outp):
    cases = json.load(open(H / "cases.json"))
    new = not Path(outp).exists()
    f = open(outp, "a", newline="")
    w = csv.writer(f)
    if new:
        w.writerow(["case", "M", "config", "threads", "rep", "iters1", "iters2", "secs1", "secs2",
                    "steady_total_per_s", "loadavg_before", "ok"])  # fmt: skip
    for c in cases:
        for t in THREADS:
            for cfg in CONFIGS:
                cal = run(binary, codes, c, cfg, t, 1, 2000)
                if not cal or float(cal.get("secs", 0) or 0) <= 0:
                    w.writerow([c["id"], c["M"], cfg, t, 0, "", "", "", "", "", "", 0])
                    f.flush()
                    continue
                rate = int(cal["moves"]) / float(cal["secs"])
                i1 = max(2000, math.ceil(rate * T1 / 2000) * 2000)
                i2 = 4 * i1
                for rep in range(1, REPS + 1):
                    load = os.getloadavg()[0]
                    r1 = run(binary, codes, c, cfg, t, rep, i1)
                    r2 = run(binary, codes, c, cfg, t, rep, i2)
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
                    w.writerow([c["id"], c["M"], cfg, t, rep, i1, i2, s1, s2, f"{tot:.6g}" if tot else "",
                                f"{load:.2f}", int(ok)])  # fmt: skip
                    f.flush()
                    print(time.strftime("%H:%M"), c["id"], cfg, t, rep, f"{tot:.4g}" if tot else "INVALID",
                          f"load {load:.1f}", flush=True)  # fmt: skip


if __name__ == "__main__":
    main(*sys.argv[1:4])
