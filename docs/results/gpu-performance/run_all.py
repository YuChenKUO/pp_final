#!/usr/bin/env python3
"""Unattended GPU performance measurements for the paper (run from the repo root).

Usage: python3 -I docs/results/gpu-performance/run_all.py OUT_DIR [--only m0,m1,...] [--quick]

Follows docs/research_positioning.md, "GPU Performance Measurements". Steps, in run order:
  m0   ptxas register / shared-memory usage of every kernel (compile only, no GPU).
  m1   walk-count sweep, fixed work: steady-state tabu steps/s and PT proposals/s (reported
       separately) and peak GPU memory, walks 128..16384, four target sizes, repeated runs.
       Steady state = walks*(I2-I1)/(secs2-secs1) from two -deterministic -iters runs with the
       same seed; I1 is calibrated once per point from a short -time run.
  m2   kernel variants, fixed work, same method as m1 at 2048 walks: PT -ptk/-ptb, tabu -tb,
       -nearcap, -noslice; plus correctness (benchmarks/throughput/check.sh, tabu -check BUG).
  m3   per-method GPU cost: wall time, peak memory and mean GPU utilisation for 100,000
       moves per walk (LNS: repairs), deterministic, one job, six target sizes.
  m4   jobs per GPU (1, 2, 4 concurrent) and D-core CPU/GPU overlap: aggregate moves/s and
       GPU utilisation for tabu, PT, PT+D-core synchronous (deterministic) and asynchronous.
  m5   nsys timelines: initialization, per-kernel time, memcpy (data transfer) time, GPU busy
       and idle time, for each method on three target sizes (deterministic) and async PT+D-core.
  m6   per-block work imbalance of D-core pool enumeration (Hamming distance tests per block,
       max/mean), from the measurement-only build scratch/gpu_perf/bin/cwsa_scanwork.
  m1t  (separate) tabu at M=12663 for the largest case, m1 sweep plus m2 tabu variants.
  m1b  success rate versus walks on the pilot suite via benchmarks/echols/benchmark.py.

Every run records foreign GPU processes (other users) seen before or during it. Before each
run the script waits up to 30 minutes for foreign GPU processes to leave; rows measured with a
foreign process are kept but marked foreign=1 and must not be used for speed claims.
Writes OUT_DIR/{m0..m6}.csv / .txt, OUT_DIR/logs/, OUT_DIR/nsys/, OUT_DIR/m1b_*/, OUT_DIR/run.log.
"""

import csv
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = next(d for d in Path(__file__).resolve().parents if (d / "Makefile").exists())
BIN = ROOT / "bin/cwsa"
SCANBIN = ROOT / "scratch/gpu_perf/bin/cwsa_scanwork"
NSYS = "/usr/local/cuda/bin/nsys"
CPUS = [4, 6, 8, 10]  # one logical CPU on each of four physical P-cores; siblings left idle
UID = os.getuid()
PHASE1 = json.loads((ROOT / "data/datasets/old_codes/phase1_candidates.json").read_text())
P1 = {c["id"]: c for c in PHASE1["cases"]}


def p1case(cid):
    c = P1[cid]
    return dict(
        id=cid,
        n=c["n"],
        d=c["d"],
        w=c["w"],
        init=ROOT / "data/datasets/old_codes" / c["input"],
        initial=c["initial"],
    )


def bcase(name, n, d, w, initial):
    return dict(id=name, n=n, d=d, w=w, init=ROOT / f"benchmarks/echols/data/{name}.txt", initial=initial)


LOG = None


def log(msg):
    line = f"{time.strftime('%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    LOG.write(line + "\n")
    LOG.flush()


def foreign_gpu_pids(own=()):
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=30,
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return {"nvidia-smi-failed"}
    pids = set()
    for tok in out.split():
        if tok.isdigit() and int(tok) not in own:
            pid = int(tok)
            try:
                if os.stat(f"/proc/{pid}").st_uid == UID:
                    continue  # our own leftover is still interference, but cannot happen here
            except OSError:
                pass
            pids.add(pid)
    return pids


def wait_clean():
    for _ in range(60):
        f = foreign_gpu_pids()
        if not f:
            return False
        log(f"foreign GPU process(es) {sorted(map(str, f))}; waiting 30 s")
        time.sleep(30)
    log("still foreign GPU processes after 30 min; measuring anyway (marked foreign=1)")
    return True


class Sampler:
    """Samples GPU memory.used and utilization.gpu every 200 ms, and foreign compute PIDs."""

    def __init__(self, path):
        self.path = path
        self.proc = subprocess.Popen(
            [
                "nvidia-smi",
                "--query-gpu=timestamp,memory.used,utilization.gpu",
                "--format=csv,noheader,nounits",
                "-lms",
                "200",
            ],
            stdout=open(path, "w"),
            stderr=subprocess.DEVNULL,
        )
        self.foreign = set()
        self.own = set()
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._watch, daemon=True)
        self.thread.start()

    def _watch(self):
        while not self._stop.wait(5):
            self.foreign |= foreign_gpu_pids(self.own)

    def stop(self):
        self._stop.set()
        self.thread.join()
        self.proc.terminate()
        self.proc.wait()
        mem, util = [], []
        for line in Path(self.path).read_text().splitlines():
            parts = [x.strip() for x in line.split(",")]
            if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
                mem.append(int(parts[1]))
                util.append(int(parts[2]))
        return dict(
            peak_mem_mib=max(mem) if mem else None,
            mean_util=round(sum(util) / len(util), 1) if util else None,
            util_samples=len(util),
        )


def parse_result(text):
    for line in reversed(text.splitlines()):
        if line.startswith("RESULT"):
            f = dict(tok.split("=", 1) for tok in line.split()[1:] if "=" in tok)
            return f
    return {}


def run_jobs(cmds, tag, timeout=1800):
    """Run commands concurrently (each pinned to its own CPU); returns per-job dicts and sample stats."""
    pre_foreign = wait_clean()
    logs = OUT / "logs"
    samp = Sampler(logs / f"{tag}.gpu.csv")
    procs = []
    t0 = time.monotonic()
    for i, cmd in enumerate(cmds):
        full = ["taskset", "-c", str(CPUS[i % len(CPUS)]), *map(str, cmd)]
        out = open(logs / f"{tag}.j{i}.log", "w")
        p = subprocess.Popen(
            full,
            stdout=out,
            stderr=subprocess.STDOUT,
            cwd=ROOT,
            env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"),
        )
        samp.own.add(p.pid)
        procs.append((p, out, time.monotonic()))
    jobs = []
    for i, (p, out, start) in enumerate(procs):
        killed = False
        try:
            p.wait(timeout=max(1, timeout - (time.monotonic() - t0)))
        except subprocess.TimeoutExpired:
            p.terminate()
            try:
                p.wait(30)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            killed = True
        out.close()
        text = (logs / f"{tag}.j{i}.log").read_text(errors="replace")
        jobs.append(
            dict(
                wall=time.monotonic() - start,
                rc=p.returncode,
                killed=killed,
                res=parse_result(text),
                text=text,
            )
        )
    stats = samp.stop()
    stats["foreign"] = int(pre_foreign or bool(samp.foreign))
    return jobs, stats


def writer(name, fields):
    path = OUT / f"{name}.csv"
    new = not path.exists()
    f = open(path, "a", newline="")
    w = csv.DictWriter(f, fieldnames=fields)
    if new:
        w.writeheader()
    return f, w


def base(case, M, walks, seed):
    return [
        BIN,
        case["n"],
        case["d"],
        case["w"],
        M,
        "-init",
        case["init"],
        "-keep",
        case["initial"],
        "-walks",
        walks,
        "-seed",
        seed,
    ]


ENGINES = {"tabu": ["-tabu", "-restart", "20000"], "pt": ["-pt", "0.3", "3.0"]}


def steady(case, M, walks, flags, windows, reps, tag, extra_row, w, f, label):
    """Calibrate I1 from a short -time run, then reps x two fixed-work runs; one CSV row per rep."""
    t1, t2 = windows
    cal_cmd = base(case, M, walks, 1) + flags + ["-iters", "1e12", "-time", t1, "-o", OUT / "logs/code.txt"]
    jobs, _ = run_jobs([cal_cmd], f"{tag}_cal", timeout=t1 + 900)
    r = jobs[0]["res"]
    if not r or int(r.get("moves", 0)) <= 0:
        err = jobs[0]["text"].strip().splitlines()[-1:] or ["no output"]
        w.writerow(dict(extra_row, ok=0, note=f"calibration failed: {err[0][:120]}"))
        f.flush()
        log(f"{label}: calibration failed ({err[0][:120]})")
        return
    i1 = max(1000, int(r["moves"]) // 1000 * 1000)
    i2 = i1 * (t2 // t1)
    for rep in range(1, reps + 1):
        res, foreign, found, peak, util = [], 0, 0, None, None
        for it in (i1, i2):
            cmd = (
                base(case, M, walks, rep)
                + flags
                + ["-deterministic", "-iters", it, "-o", OUT / "logs/code.txt"]
            )
            jobs, st = run_jobs([cmd], f"{tag}_r{rep}_i{it}", timeout=8 * t2 + 900)
            rr = jobs[0]["res"]
            res.append((int(rr.get("moves", 0)), float(rr.get("secs", 0) or 0)))
            foreign |= st["foreign"]
            found |= int(rr.get("found", 0))
            if "BUG" in jobs[0]["text"]:
                found |= 2
            if it == i2:
                peak, util = st["peak_mem_mib"], st["mean_util"]
        (m1_, s1), (m2_, s2) = res
        ok = m1_ == i1 and m2_ == i2 and s2 > s1 and not found
        rate = walks * (m2_ - m1_) / (s2 - s1) if ok else None
        row = dict(
            extra_row,
            rep=rep,
            iters1=i1,
            iters2=i2,
            secs1=s1,
            secs2=s2,
            steady_total_per_s=f"{rate:.6g}" if rate else "",
            steady_per_walk_per_s=f"{rate / walks:.6g}" if rate else "",
            peak_mem_mib=peak,
            mean_util=util,
            found=found,
            foreign=foreign,
            ok=int(ok),
            note="",
        )
        w.writerow(row)
        f.flush()
        log(
            f"{label} rep={rep}: {row['steady_total_per_s'] or 'INVALID'} /s, peak {peak} MiB, foreign={foreign}"
        )


STEADY_FIELDS = [
    "case",
    "M",
    "engine",
    "config",
    "walks",
    "rep",
    "iters1",
    "iters2",
    "secs1",
    "secs2",
    "steady_total_per_s",
    "steady_per_walk_per_s",
    "peak_mem_mib",
    "mean_util",
    "found",
    "foreign",
    "ok",
    "note",
]
STEADY_CASES = [
    (bcase("frontier_29_8_7_352", 29, 8, 7, 352), 353, (5, 20), 3),
    (bcase("known_31_8_8_1352", 31, 8, 8, 1352), 1354, (5, 20), 3),
    (bcase("setA_62_10_8_3730", 62, 10, 8, 3730), 3732, (10, 30), 3),
    (p1case("old233_48_8_8"), 12649, (20, 60), 2),
]


def m1(quick):
    cases = STEADY_CASES
    walks_list = [128, 256, 512, 1024, 2048, 4096, 8192, 16384]
    if quick:
        cases, walks_list = [(cases[0][0], cases[0][1], (3, 6), 1)], [256, 2048]
    f, w = writer("m1", STEADY_FIELDS)
    for case, M, windows, reps in cases:
        for engine, flags in ENGINES.items():
            for walks in walks_list:
                row = dict(case=case["id"], M=M, engine=engine, config="default", walks=walks)
                steady(
                    case,
                    M,
                    walks,
                    flags,
                    windows,
                    reps,
                    f"m1_{case['id']}_{engine}_w{walks}",
                    row,
                    w,
                    f,
                    f"m1 {case['id']} {engine} walks={walks}",
                )
    f.close()


KERNEL_VARIANTS = {
    "pt": [
        ["-ptk", "0"],
        ["-ptk", "1"],
        ["-ptk", "2", "-ptb", "64"],
        ["-ptk", "2", "-ptb", "128"],
        ["-ptk", "2", "-ptb", "256"],
        ["-ptk", "3", "-ptb", "256"],
    ],
    "tabu": [
        ["-tb", "128"],
        ["-tb", "256"],
        ["-tb", "512"],
        ["-nearcap", "1"],
        ["-nearcap", "128"],
        ["-nearcap", "1024"],
        ["-noslice"],
    ],
}


def m2(quick):
    cases = STEADY_CASES
    if quick:
        cases = [(cases[0][0], cases[0][1], (3, 6), 1)]
    f, w = writer("m2", STEADY_FIELDS)
    for case, M, windows, reps in cases:
        for engine, variants in KERNEL_VARIANTS.items():
            for v in variants[:2] if quick else variants:
                cfg = " ".join(v)
                row = dict(case=case["id"], M=M, engine=engine, config=cfg, walks=2048)
                steady(
                    case,
                    M,
                    2048,
                    ENGINES[engine] + v,
                    windows,
                    reps,
                    f"m2_{case['id']}_{engine}_{cfg.replace(' ', '')}",
                    row,
                    w,
                    f,
                    f"m2 {case['id']} {engine} {cfg}",
                )
    f.close()
    # correctness: PT kernel variants follow the same trajectory (equal -check hashes)
    wait_clean()
    with open(OUT / "m2_check.txt", "w") as out:
        rc = subprocess.run(
            ["bash", "benchmarks/throughput/check.sh"], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT
        ).returncode
        out.write(f"\ncheck.sh exit {rc}\n")
        # tabu cannot be hash-checked (atomics); -check recomputes the first walks and prints BUG
        for case, M, _, _ in cases:
            for v in KERNEL_VARIANTS["tabu"][: 2 if quick else None]:
                cmd = (
                    base(case, M, 2048, 1)
                    + ENGINES["tabu"]
                    + v
                    + ["-deterministic", "-iters", 2000, "-check", "-o", OUT / "logs/code.txt"]
                )
                jobs, _ = run_jobs([cmd], f"m2_check_{case['id']}_{''.join(v)}", timeout=900)
                bug = "BUG" in jobs[0]["text"]
                out.write(f"tabu -check {case['id']} {' '.join(v)}: {'BUG' if bug else 'ok'}\n")
    log(f"m2 correctness: check.sh exit {rc}; see m2_check.txt")


METHODS = {
    "gpu_tabu": ["-tabu", "-restart", "20000"],
    "dcore": ["-tabu", "-restart", "20000", "-dcore-iters", "20000", "-pool-iters", "5000", "-dtheta", "0.9"],
    "pt": ["-pt", "0.3", "3.0", "-restart", "20000"],
    "pt_dcore": [
        "-pt",
        "0.3",
        "3.0",
        "-restart",
        "20000",
        "-dcore-iters",
        "20000",
        "-pool-iters",
        "5000",
        "-dtheta",
        "0.9",
    ],
}


def m3(quick):
    ids = [
        "old233_39_8_5",
        "old233_30_8_7",
        "old233_35_8_8",
        "old233_62_10_8",
        "old233_44_8_8",
        "old233_48_8_8",
    ]
    if quick:
        ids = ids[1:2]
    fields = [
        "case",
        "n",
        "d",
        "w",
        "M",
        "method",
        "work",
        "wall_s",
        "solver_secs",
        "moves",
        "dcore_rounds",
        "found",
        "peak_mem_mib",
        "mean_util",
        "foreign",
        "rc",
        "killed",
    ]
    f, w = writer("m3", fields)
    for cid in ids:
        case = p1case(cid)
        for method in [*METHODS, "lns"]:
            work = 2000 if quick else 100000
            if method == "lns":
                M = case["initial"] + 1
                cmd = [
                    BIN,
                    case["n"],
                    case["d"],
                    case["w"],
                    M,
                    "-init",
                    case["init"],
                    "-lns",
                    "6",
                    "-deterministic",
                    "-iters",
                    work,
                    "-seed",
                    1,
                    "-o",
                    OUT / "logs/m3.code.txt",
                ]
            else:
                M = (
                    case["initial"] + 2
                )  # one beyond the Phase 1 target, so the fixed work is rarely cut short
                cmd = (
                    base(case, M, 2048, 1)
                    + METHODS[method]
                    + ["-deterministic", "-iters", work, "-o", OUT / "logs/m3.code.txt"]
                )
            jobs, st = run_jobs([cmd], f"m3_{cid}_{method}", timeout=3600)
            j, r = jobs[0], jobs[0]["res"]
            row = dict(
                case=cid,
                n=case["n"],
                d=case["d"],
                w=case["w"],
                M=M,
                method=method,
                work=work,
                wall_s=f"{j['wall']:.2f}",
                solver_secs=r.get("secs", ""),
                moves=r.get("moves", ""),
                dcore_rounds=r.get("dcore_rounds", ""),
                found=r.get("found", ""),
                peak_mem_mib=st["peak_mem_mib"],
                mean_util=st["mean_util"],
                foreign=st["foreign"],
                rc=j["rc"],
                killed=int(j["killed"]),
            )
            w.writerow(row)
            f.flush()
            log(
                f"m3 {cid} {method}: wall {row['wall_s']} s, peak {row['peak_mem_mib']} MiB, "
                f"util {row['mean_util']}%, found={row['found']} foreign={row['foreign']} killed={row['killed']}"
            )
    f.close()


def m4(quick):
    secs = 20 if quick else 60
    configs = {
        "tabu": ["-tabu", "-restart", "20000", "-iters", "1e12", "-time", secs],
        "pt": ["-pt", "0.3", "3.0", "-restart", "20000", "-iters", "1e12", "-time", secs],
        # Phase 1 style: deterministic, D-core every 20,000 moves, run synchronously (GPU waits).
        "pt_dcore_sync": [
            "-pt",
            "0.3",
            "3.0",
            "-restart",
            "20000",
            "-deterministic",
            "-dcore-iters",
            "20000",
            "-pool-iters",
            "5000",
            "-dtheta",
            "0.9",
            "-checkpoint-iters",
            "1",
            "-checkpoint-seconds",
            secs,
        ],
        # Time mode: D-core every 10 s, host clique asynchronous (search continues meanwhile).
        "pt_dcore_async": [
            "-pt",
            "0.3",
            "3.0",
            "-restart",
            "20000",
            "-dcore",
            "10",
            "-dtheta",
            "0.9",
            "-iters",
            "1e12",
            "-time",
            secs,
        ],
    }
    ids = ["old233_30_8_7", "old233_35_8_8"]
    jobs_list = [1, 2, 4]
    reps = 2
    if quick:
        ids, jobs_list, reps = ids[:1], [1, 2], 1
    fields = [
        "case",
        "M",
        "config",
        "jobs",
        "rep",
        "secs",
        "per_job_moves_per_s",
        "aggregate_moves_per_s",
        "aggregate_per_walk_per_s",
        "dcore_rounds",
        "peak_mem_mib",
        "mean_util",
        "foreign",
        "ok",
    ]
    f, w = writer("m4", fields)
    for cid in ids:
        case = p1case(cid)
        M = case["initial"] + 2
        for name, flags in configs.items():
            for n in jobs_list:
                for rep in range(1, reps + 1):
                    cmds = [
                        base(case, M, 2048, 100 * rep + i) + flags + ["-o", OUT / f"logs/m4.code{i}.txt"]
                        for i in range(n)
                    ]
                    jobs, st = run_jobs(cmds, f"m4_{cid}_{name}_j{n}_r{rep}", timeout=secs + 900)
                    rates = []
                    for j in jobs:
                        r = j["res"]
                        mv, s = int(r.get("moves", 0)), float(r.get("secs", 0) or 0)
                        rates.append(2048 * mv / s if s > 0 else 0.0)
                    ok = all(x > 0 for x in rates) and not any(int(j["res"].get("found", 0)) for j in jobs)
                    row = dict(
                        case=cid,
                        M=M,
                        config=name,
                        jobs=n,
                        rep=rep,
                        secs=secs,
                        per_job_moves_per_s=";".join(f"{x:.4g}" for x in rates),
                        aggregate_moves_per_s=f"{sum(rates):.6g}",
                        aggregate_per_walk_per_s=f"{sum(rates) / 2048:.6g}",
                        dcore_rounds=";".join(str(j["res"].get("dcore_rounds", "")) for j in jobs),
                        peak_mem_mib=st["peak_mem_mib"],
                        mean_util=st["mean_util"],
                        foreign=st["foreign"],
                        ok=int(ok),
                    )
                    w.writerow(row)
                    f.flush()
                    log(
                        f"m4 {cid} {name} jobs={n} rep={rep}: aggregate {row['aggregate_moves_per_s']} moves/s, "
                        f"util {row['mean_util']}%, foreign={row['foreign']}"
                    )
    f.close()


def m0(quick):
    """ptxas -v resource usage of every kernel (compile only)."""
    out = OUT / "m0_ptxas.txt"
    r = subprocess.run(
        [
            "/usr/local/cuda/bin/nvcc",
            "-O3",
            "-std=c++17",
            "-gencode",
            "arch=compute_89,code=sm_89",
            "-Xptxas",
            "-v",
            "-o",
            str(OUT / "logs/cwsa_ptxas"),
            "src/cwsa.cu",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    out.write_text(r.stdout + r.stderr)
    log(f"m0 ptxas written ({r.returncode})")


def nsys_analyse(sqlite_path):
    import sqlite3

    con = sqlite3.connect(sqlite_path)
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    names = dict(q("SELECT id, value FROM StringIds"))
    kern = q("SELECT start, end, shortName FROM CUPTI_ACTIVITY_KIND_KERNEL")
    try:
        mem = q("SELECT start, end, copyKind, bytes FROM CUPTI_ACTIVITY_KIND_MEMCPY")
    except sqlite3.OperationalError:
        mem = []
    api = q("SELECT start, end FROM CUPTI_ACTIVITY_KIND_RUNTIME")
    t0 = min([a for a, _ in api] + [a for a, _, _ in kern])
    t1 = max([b for _, b in api] + [b for _, b, _ in kern])
    walk_names = ("annealKernel", "ptWarpKernel", "ptBlockKernel", "ptSmemKernel", "tabuKernel")
    first_walk = min((a for a, _, n in kern if names.get(n, "").startswith(walk_names)), default=None)
    per = {}
    for a, b, n in kern:
        per[names.get(n, str(n))] = per.get(names.get(n, str(n)), 0) + (b - a)
    ivs = sorted([(a, b) for a, b, _ in kern] + [(a, b) for a, b, _, _ in mem])
    busy, cur_a, cur_b = 0, None, None
    for a, b in ivs:
        if cur_b is None or a > cur_b:
            if cur_b is not None:
                busy += cur_b - cur_a
            cur_a, cur_b = a, b
        else:
            cur_b = max(cur_b, b)
    if cur_b is not None:
        busy += cur_b - cur_a
    kinds = {1: "H2D", 2: "D2H", 8: "D2D"}
    memt = {}
    for a, b, k, nbytes in mem:
        key = kinds.get(k, str(k))
        t, nb = memt.get(key, (0, 0))
        memt[key] = (t + b - a, nb + nbytes)
    return dict(
        cuda_span_s=(t1 - t0) / 1e9,
        init_to_first_walk_kernel_s=(first_walk - t0) / 1e9 if first_walk else None,
        gpu_busy_s=busy / 1e9,
        gpu_idle_s=(t1 - t0 - busy) / 1e9,
        kernels_s={k: round(v / 1e9, 4) for k, v in sorted(per.items(), key=lambda kv: -kv[1])},
        memcpy_s_bytes={k: (round(t / 1e9, 4), nb) for k, (t, nb) in memt.items()},
    )


def m5(quick):
    d = OUT / "nsys"
    d.mkdir(exist_ok=True)
    work = 2000 if quick else 40000
    ids = ["old233_30_8_7"] if quick else ["old233_30_8_7", "old233_35_8_8", "old233_48_8_8"]
    runs = []
    for cid in ids:
        case = p1case(cid)
        M = case["initial"] + 2
        for method, flags in METHODS.items():
            runs.append(
                (f"{cid}_{method}", base(case, M, 2048, 1) + flags + ["-deterministic", "-iters", work])
            )
        runs.append(
            (
                f"{cid}_lns",
                [
                    BIN,
                    case["n"],
                    case["d"],
                    case["w"],
                    case["initial"] + 1,
                    "-init",
                    case["init"],
                    "-lns",
                    "6",
                    "-deterministic",
                    "-iters",
                    200 if quick else 2000,
                    "-seed",
                    1,
                ],
            )
        )
        if cid != "old233_48_8_8":
            runs.append(
                (
                    f"{cid}_pt_dcore_async",
                    base(case, M, 2048, 1)
                    + [
                        "-pt",
                        "0.3",
                        "3.0",
                        "-restart",
                        "20000",
                        "-dcore",
                        "10",
                        "-dtheta",
                        "0.9",
                        "-iters",
                        "1e12",
                        "-time",
                        10 if quick else 40,
                    ],
                )
            )
    fields = [
        "run",
        "cuda_span_s",
        "init_to_first_walk_kernel_s",
        "gpu_busy_s",
        "gpu_idle_s",
        "kernels_s",
        "memcpy_s_bytes",
        "foreign",
    ]
    f, w = writer("m5", fields)
    for name, cmd in runs:
        foreign = wait_clean()
        rep = d / name
        full = [
            NSYS,
            "profile",
            "-t",
            "cuda",
            "--sample=none",
            "--cpuctxsw=none",
            "--force-overwrite",
            "true",
            "-o",
            str(rep),
            "taskset",
            "-c",
            str(CPUS[0]),
            *map(str, cmd),
            "-o",
            str(OUT / "logs/code.txt"),
        ]
        with open(d / f"{name}.log", "w") as lf:
            subprocess.run(
                full,
                cwd=ROOT,
                stdout=lf,
                stderr=subprocess.STDOUT,
                env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"),
                timeout=3600,
            )
        subprocess.run(
            [
                NSYS,
                "export",
                "--type",
                "sqlite",
                "--force-overwrite",
                "true",
                "-o",
                f"{rep}.sqlite",
                f"{rep}.nsys-rep",
            ],
            cwd=ROOT,
            capture_output=True,
        )
        try:
            a = nsys_analyse(f"{rep}.sqlite")
        except Exception as error:  # record and continue
            log(f"m5 {name}: analysis failed {error!r}")
            continue
        foreign |= bool(foreign_gpu_pids())
        w.writerow(
            dict(
                run=name,
                **{k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in a.items()},
                foreign=int(foreign),
            )
        )
        f.flush()
        log(
            f"m5 {name}: span {a['cuda_span_s']:.1f}s busy {a['gpu_busy_s']:.1f}s idle {a['gpu_idle_s']:.1f}s "
            f"init {a['init_to_first_walk_kernel_s']}"
        )
    f.close()


def m6(quick):
    ids = [
        "old233_39_8_5",
        "old233_30_8_7",
        "old233_35_8_8",
        "old233_62_10_8",
        "old233_44_8_8",
        "old233_48_8_8",
    ]
    if quick:
        ids = ids[1:2]
    fields = [
        "case",
        "M",
        "method",
        "round",
        "backbone",
        "total_words",
        "launches",
        "blocks",
        "tests",
        "mean",
        "max",
        "min",
        "max_over_mean",
        "foreign",
    ]
    f, w = writer("m6", fields)
    for cid in ids:
        case = p1case(cid)
        M = case["initial"] + 2
        for method in ("dcore", "pt_dcore"):
            cmd = (
                [SCANBIN, *base(case, M, 2048, 1)[1:]]
                + METHODS[method]
                + ["-deterministic", "-iters", 40000 if quick else 100000, "-o", OUT / "logs/code.txt"]
            )
            jobs, st = run_jobs([cmd], f"m6_{cid}_{method}", timeout=3600)
            k = 0
            for line in jobs[0]["text"].splitlines():
                if line.startswith("SCANWORK"):
                    k += 1
                    v = dict(tok.split("=", 1) for tok in line.split()[1:])
                    w.writerow(
                        dict(
                            case=cid,
                            M=M,
                            method=method,
                            round=k,
                            backbone=v["backbone"],
                            total_words=v["total"],
                            launches=v["launches"],
                            blocks=v["blocks"],
                            tests=v["tests"],
                            mean=v["mean"],
                            max=v["max"],
                            min=v["min"],
                            max_over_mean=v["max_over_mean"],
                            foreign=st["foreign"],
                        )
                    )
            f.flush()
            log(f"m6 {cid} {method}: {k} enumerations recorded, foreign={st['foreign']}")
    f.close()


def m1t(quick):
    """Rerun of tabu at the largest size with a target beyond the best known code (A(48,8,8) >= 12662
    in results/found), because at M=12649 tabu solved within the calibration window."""
    case, windows, reps = p1case("old233_48_8_8"), (20, 60), 2
    M = 12663
    f, w = writer("m1t", STEADY_FIELDS)
    for walks in [128, 256, 512, 1024, 2048, 4096, 8192, 16384]:
        row = dict(case=case["id"], M=M, engine="tabu", config="default", walks=walks)
        steady(
            case,
            M,
            walks,
            ENGINES["tabu"],
            windows,
            reps,
            f"m1t_w{walks}",
            row,
            w,
            f,
            f"m1t tabu walks={walks}",
        )
    for v in KERNEL_VARIANTS["tabu"]:
        cfg = " ".join(v)
        row = dict(case=case["id"], M=M, engine="tabu", config=cfg, walks=2048)
        steady(
            case,
            M,
            2048,
            ENGINES["tabu"] + v,
            windows,
            reps,
            f"m2t_{cfg.replace(' ', '')}",
            row,
            w,
            f,
            f"m2t tabu {cfg}",
        )
    f.close()


def m1b(quick):
    walks_list = [256, 1024, 4096] if not quick else [256]
    for walks in walks_list:
        out = OUT / f"m1b_pilot_walks{walks}"
        wait_clean()
        cmd = [
            "python3",
            "-u",
            "benchmarks/echols/benchmark.py",
            "--suite",
            "pilot",
            "--methods",
            "gpu_tabu,dcore,pt,pt_dcore",
            "--seeds",
            "1,2,3" if not quick else "1",
            "--seconds",
            "60" if not quick else "5",
            "--walks",
            str(walks),
            "--cpu-workers",
            "1",
            "--cpus",
            str(CPUS[0]),
            "--gpu",
            "0",
            "--out",
            str(out),
        ]
        log(f"m1b walks={walks}: {' '.join(cmd)}")
        with open(OUT / f"m1b_walks{walks}.log", "w") as lf:
            rc = subprocess.run(cmd, cwd=ROOT, stdout=lf, stderr=subprocess.STDOUT).returncode
        log(f"m1b walks={walks} finished rc={rc}")


def main():
    global OUT, LOG
    OUT = Path(sys.argv[1]).resolve()
    only = "m0,m1,m2,m3,m4,m5,m6,m1b"
    quick = "--quick" in sys.argv
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    (OUT / "logs").mkdir(parents=True, exist_ok=True)
    LOG = open(OUT / "run.log", "a")
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    info = dict(
        commit=commit,
        binary_sha256=hashlib.sha256(BIN.read_bytes()).hexdigest(),
        cpus=CPUS,
        only=only,
        quick=quick,
        gpu=subprocess.run(
            ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
        ).stdout.strip(),
        host=os.uname().nodename,
        started=time.strftime("%Y-%m-%d %H:%M:%S %Z"),
    )
    (OUT / "provenance.json").write_text(json.dumps(info, indent=2) + "\n")
    log(f"start {info}")
    for step in only.split(","):
        log(f"=== {step} ===")
        try:
            {"m0": m0, "m1": m1, "m2": m2, "m3": m3, "m4": m4, "m5": m5, "m6": m6, "m1b": m1b, "m1t": m1t}[
                step
            ](quick)
        except Exception as error:  # keep going with the next measurement
            log(f"{step} FAILED: {error!r}")
    log("all done")


if __name__ == "__main__":
    main()
