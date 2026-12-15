#!/usr/bin/env python3
"""E1 (reviews r7/r8): reproduce bound improvements with the evaluated configuration.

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
OUT = ROOT / "e1"
BIN = os.environ.get("CWSA_BIN", str(Path.home() / "cw-pairs/bin/cwsa-6794cb6"))
GPU = os.environ.get("CUDA_VISIBLE_DEVICES", "0")  # one dedicated GPU (index or UUID)
CPUS = os.environ.get("BOUNDS_CPUS", "0-3")
BUDGET = float(os.environ.get("E1_BUDGET", 3600))
STAGE = 150
# (n, d, w, prior size, candidate file): A(46,8,8) first, then the other large gains, then small ones.
TRIPLES = [
    (46, 8, 8, 9875, "candidate_0214"),
    (45, 8, 8, 8192, "candidate_0213"),
    (47, 8, 8, 10672, "candidate_0215"),
    (42, 8, 8, 5350, "candidate_0210"),
    (62, 10, 8, 3741, "candidate_0288"),
    (63, 10, 8, 4230, "candidate_0289"),
    (59, 10, 8, 3011, "candidate_0285"),
    (64, 10, 8, 4798, "candidate_0290"),
    (60, 10, 7, 638, "candidate_0132"),
    (29, 8, 7, 351, "candidate_0024"),
    (31, 8, 8, 1352, "candidate_0031"),
    (38, 8, 6, 303, "candidate_0054"),
]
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
    OUT.mkdir(exist_ok=True)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=GPU)
    only = set(sys.argv[1:])
    for n, d, w, prior, cand in TRIPLES:
        tag = f"{n}_{d}_{w}"
        if only and tag not in only:
            continue
        tdir = OUT / tag
        tdir.mkdir(exist_ok=True)
        cur = str(ROOT / "data/datasets/old_codes/candidate_raw" / f"{cand}.txt")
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
