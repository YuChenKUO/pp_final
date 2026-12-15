#!/usr/bin/env python3
"""E1b-3h (user request 2026-12-06: same as E1b with 3 h solver time per triple, GPU 2 only, serial; for the rebuttal)
E1b-1h (user request 2026-12-04 13:10: same as E1b with 1 h solver time per triple, GPU 2 only, serial)
E1b (user request 2026-12-03 22:15): try to beat the current public table on the 17 triples where it is
above our development bound, starting from the table's best code (fetched 2026-12-03 22:17, validated).
Same method as E1:

For each triple, start from the public table's prior code (as archived from the 2026-11-26 table,
data/datasets/old_codes/candidate_raw) and extend it one word at a time with the pre-specified
portfolio of the paper: plain tabu for 150 s, then, if unsolved, PT+D-core (-dcore 10, theta 0.9,
-clique-budget 1e6) for 150 s from the same code; 2,048 walks. Each success is checked by
src/verify.py and becomes the start code of the next step; a failed attempt retries with the next seed.
One triple at a time on meow1 GPU 2 (dedicated), a fixed wall-clock budget per triple, so GPU time =
wall time (solver time only; verification is timed separately). Binary cwsa-6794cb6 (the binary of the paired runs). Events go to e1/events.jsonl.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("BOUNDS_ROOT", Path.home() / "cw-rr"))  # working dir (local disk)
OUT = ROOT / "e1b3h"
BIN = os.environ.get("CWSA_BIN", str(Path.home() / "cw-pairs/bin/cwsa-6794cb6"))
GPU = os.environ.get("CUDA_VISIBLE_DEVICES", "0")  # one dedicated GPU (index or UUID)
CPUS = os.environ.get("BOUNDS_CPUS", "0-3")
BUDGET = float(os.environ.get("E1_BUDGET", 10800))
STAGE = 150
# (n, d, w, prior size, candidate file): A(46,8,8) first, then the other large gains, then small ones.
TRIPLES = [tuple(int(x) for x in line.split()[:4]) for line in open(ROOT / "benchmarks/bounds/e1b_urls.txt")]
INPUTS = ROOT / "benchmarks/bounds/e1b-inputs"  # table codes fetched 2026-12-03 (e1b_urls.txt), validated
STAGES = [["-tabu"], ["-pt", "0.3", "3.0", "-dcore", "10", "-clique-budget", "1000000"]]


def log(ev):
    ev["wall"] = time.time()
    with open(OUT / "events.jsonl", "a") as f:
        f.write(json.dumps(ev) + "\n")
    print(json.dumps(ev), flush=True)


def size_of(path):
    with open(path) as f:
        head = f.readline()
    return int(head.split("M=")[1].split()[0]) if head.startswith("# n=") else None


def main():
    while "ALL DONE" not in (ROOT / "e1/events.jsonl").read_text():  # run after E1
        time.sleep(60)
    OUT.mkdir(exist_ok=True)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=GPU)
    only = set(sys.argv[1:])
    for n, d, w, prior in TRIPLES:
        tag = f"{n}_{d}_{w}"
        if only and tag not in only:
            continue
        tdir = OUT / tag
        tdir.mkdir(exist_ok=True)
        cur = str(INPUTS / f"a{n}.{d}.{w}.{prior}.txt")
        size = prior
        t0 = time.monotonic()
        used = 0.0  # solver seconds; verification is excluded from the budget
        seed = 0
        log(dict(ev="start", triple=tag, prior=prior, budget=BUDGET))
        while used < BUDGET:
            seed += 1
            M = size + 1
            out = tdir / f"M{M}_s{seed}.txt"
            solved = False
            for k, flags in enumerate(STAGES):
                left = BUDGET - used
                if left <= 1:
                    break
                lim = min(STAGE, left)
                cmd = [
                    "taskset",
                    "-c",
                    CPUS,
                    BIN,
                    str(n),
                    str(d),
                    str(w),
                    str(M),
                    *flags,
                    "-init",
                    cur,
                    "-keep",
                    str(size),
                    "-seed",
                    str(seed),
                    "-walks",
                    "2048",
                    "-iters",
                    "1e12",
                    "-time",
                    f"{lim:.1f}",
                    "-restart",
                    "20000",
                    "-o",
                    str(out),
                ]
                ts = time.monotonic()
                with open(tdir / f"M{M}_s{seed}_stage{k}.log", "w") as lf:
                    rc = subprocess.call(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, timeout=lim + 120)
                dt = time.monotonic() - ts
                used += dt
                ok = rc == 0 and out.exists() and size_of(out) == M
                if ok:
                    v = subprocess.run(
                        [sys.executable, str(ROOT / "src/verify.py"), str(out)],
                        capture_output=True,
                        text=True,
                    )
                    ok = v.returncode == 0
                    log(dict(ev="verify", triple=tag, M=M, rc=v.returncode, out=v.stdout.strip()[-200:]))
                log(
                    dict(
                        ev="attempt",
                        triple=tag,
                        M=M,
                        seed=seed,
                        stage=k,
                        rc=rc,
                        secs=round(dt, 1),
                        solved=ok,
                        solver_secs=round(used, 1),
                        elapsed=round(time.monotonic() - t0, 1),
                    )
                )
                if ok:
                    solved = True
                    break
            if solved:
                cur, size = str(out), M
        log(
            dict(
                ev="end",
                triple=tag,
                prior=prior,
                reached=size,
                gain=size - prior,
                solver_secs=round(used, 1),
                elapsed=round(time.monotonic() - t0, 1),
            )
        )
    log(dict(ev="ALL DONE"))


if __name__ == "__main__":
    main()
