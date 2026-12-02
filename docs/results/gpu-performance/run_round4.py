#!/usr/bin/env python3
"""GPU performance measurements, round 4, for the asynchronous-D-core paper (origin/main 5d525ec).

Usage: python3 -I docs/results/gpu-performance/run_round4.py OUT_DIR [--only h,k,q,a,c] [--quick]

Binaries (built as in README.md): scratch/gpu_perf/bin/cwsa_5d525ec and cwsa_cpu_5d525ec (built from origin/main 5d525ec), and
cwsa_pre_f838dab (the tabu kernel before the optimisations). One job on an otherwise idle GPU, host work
pinned; every row records foreign GPU processes. Instances: docs/results/gpu-performance/strat/selection.json (12,
one per d x w-tier x M-tier stratum) and selection23.json (23, two per stratum where possible).
  h  hardware and software description.
  k  pending C7: tabu optimisation breakdown and kernel variants, 12 instances x 3 repeats, fixed work
     (two -iters runs, same seed). Tabu: pre-f838dab, -tb 128 -noslice, -tb 128, default, -tb 512,
     -nearcap 1, -noslice. PT: -ptk 0, 1, 2 (-ptb 64/128/256), 3 (-ptb 256). Target: best known + 1.
  q  plain tabu and PT steps/s per walk, 23 instances x seeds 1,2, Phase 1 target, 60 s.
  a  the paper's asynchronous D-core (-dcore 10 -clique-budget 1000000, 300 s, as benchmark methods
     dcore_b1m and pt_dcore_b1m), 23 instances x seeds 1,2 x {tabu, PT}, under nsys: share of time the
     walks are paused by D-core (stage times from the log, walk-kernel time from nsys), GPU busy/idle,
     enumeration and pool-heuristic kernel time, round outcomes, success.
  c  pending C5 throughput part: CPU port (same algorithm) steps/s with 1, 2, 4, 8 P-core threads and
     16 threads (8 P-cores + 8 E-cores, no SMT siblings), 12 instances x {tabu, PT}, fixed work, 2 repeats.
At the end it writes OUT_DIR/ALL_DONE, which ncu_round4.sh waits for.
"""

import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_all as R  # noqa: E402
import run_round3 as R3  # noqa: E402

R.BIN = R.ROOT / "scratch/gpu_perf/bin/cwsa_5d525ec"
CPUBIN = R.ROOT / "scratch/gpu_perf/bin/cwsa_cpu_5d525ec"
SEL12, SEL23 = R3.SEL12, R3.SEL23
ASYNC = {
    "tabu": ["-dcore", "10", "-clique-budget", "1000000"],
    "pt": ["-pt", "0.3", "3.0", "-dcore", "10", "-clique-budget", "1000000"],
}
CPU_SETS = {
    1: "0",
    2: "0,2",
    4: "0,2,4,6",
    8: "0,2,4,6,8,10,12,14",
    16: "0,2,4,6,8,10,12,14,16,17,18,19,20,21,22,23",
}

STAGE = re.compile(
    r"dcore stages: copy ([\d.]+)s, elite\+freq ([\d.]+)s, backbone ([\d.]+)s, pool enum ([\d.]+)s"
)
QUICK = re.compile(r"dcore stages: quick exact check ([\d.]+)s")


def parse_async_log(text):
    stages = [sum(map(float, m.groups())) for m in STAGE.finditer(text)]
    quick = [float(x) for x in QUICK.findall(text)]
    res = R.parse_result(text)
    return dict(
        found=res.get("found", ""),
        moves=res.get("moves", ""),
        solver_secs=res.get("secs", ""),
        dcore_rounds=res.get("dcore_rounds", ""),
        completed_by_core=int("completed by difference core" in text),
        completed_gpu_heuristic=int("GPU pool search found it" in text),
        stage_s=f"{sum(stages):.3f}",
        quick_s=f"{sum(quick):.3f}",
        gpu_heuristic_rounds=text.count("GPU pool search ("),
        backbone_dead=text.count("backbone dead"),
        clique_budget_hits=text.count("budget hit, lower"),
        pool_too_large=text.count("too large for exact clique"),
        enum_unavailable=text.count("pool enumeration unavailable"),
        clique_nodes_total=sum(int(x) for x in re.findall(r"dcore clique nodes (\d+)", text)),
    )


def a(quick):
    d = R.OUT / "nsys"
    d.mkdir(exist_ok=True)
    secs = 20 if quick else 300
    fields = [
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
        "moves",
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
        "clique_nodes_total",
        "foreign",
        "rc",
    ]
    f, w = R.writer("a", fields)
    walk_names = ("tabuKernel", "annealKernel", "ptWarpKernel", "ptBlockKernel", "ptSmemKernel")
    for s in SEL23[:1] if quick else SEL23:
        c, M = R.p1case(s["id"]), s["phase1_target"]
        for seed in (1,) if quick else (1, 2):
            for engine, fl in ASYNC.items():
                tag = f"{s['id']}_{engine}_s{seed}"
                foreign = R.wait_clean()
                cmd = (
                    R.base(c, M, 2048, seed)
                    + fl
                    + ["-restart", "20000", "-iters", "1e12", "-time", secs, "-o", R.OUT / "logs/code.txt"]
                )
                rep = d / tag
                full = [
                    R.NSYS,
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
                    R3.CLIQUE_CPUS,
                    *map(str, cmd),
                ]
                t0 = time.monotonic()
                with open(d / f"{tag}.log", "w") as lf:
                    try:
                        rc = subprocess.run(
                            full,
                            cwd=R.ROOT,
                            stdout=lf,
                            stderr=subprocess.STDOUT,
                            env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"),
                            timeout=secs + 900,
                        ).returncode
                    except subprocess.TimeoutExpired:
                        rc = "timeout"
                wall = time.monotonic() - t0
                subprocess.run(
                    [
                        R.NSYS,
                        "export",
                        "--type",
                        "sqlite",
                        "--force-overwrite",
                        "true",
                        "-o",
                        f"{rep}.sqlite",
                        f"{rep}.nsys-rep",
                    ],
                    cwd=R.ROOT,
                    capture_output=True,
                )
                row = dict(
                    case=s["id"],
                    stratum=s["stratum"],
                    M=M,
                    engine=engine,
                    seed=seed,
                    wall_s=f"{wall:.2f}",
                    rc=rc,
                )
                row.update(parse_async_log((d / f"{tag}.log").read_text(errors="replace")))
                try:
                    an = R.nsys_analyse(f"{rep}.sqlite")
                    ks = an["kernels_s"]
                    walk = sum(v for k_, v in ks.items() if k_ in walk_names)
                    span = an["cuda_span_s"]
                    paused = (
                        float(row["stage_s"])
                        + float(row["quick_s"])
                        + ks.get("poolStep", 0)
                        + ks.get("poolInit", 0)
                    )
                    row.update(
                        cuda_span_s=f"{span:.3f}",
                        gpu_busy_s=f"{an['gpu_busy_s']:.3f}",
                        gpu_idle_s=f"{an['gpu_idle_s']:.3f}",
                        walk_kernel_s=f"{walk:.3f}",
                        scan_kernel_s=f"{ks.get('scanKernel', 0):.3f}",
                        pool_kernel_s=f"{ks.get('poolStep', 0) + ks.get('poolInit', 0):.3f}",
                        memcpy_s=f"{sum(t for t, _ in an['memcpy_s_bytes'].values()):.3f}",
                        init_s=an["init_to_first_walk_kernel_s"],
                        pause_share=f"{paused / span:.4f}" if span else "",
                        walk_kernel_share=f"{walk / span:.4f}" if span else "",
                    )
                except Exception as error:
                    R.log(f"a {tag}: nsys analysis failed {error!r}")
                foreign |= bool(R.foreign_gpu_pids())
                row["foreign"] = int(foreign)
                Path(f"{rep}.nsys-rep").unlink(missing_ok=True)
                w.writerow(row)
                f.flush()
                R.log(
                    f"a {tag}: wall {wall:.0f}s pause {row.get('pause_share')} walk {row.get('walk_kernel_share')} "
                    f"found={row['found']} rounds={row['dcore_rounds']} foreign={row['foreign']}"
                )
    f.close()


def cpu_load_others():
    """Load average minus nothing: recorded as context, since other users share the CPUs."""
    return os.getloadavg()[0]


def c(quick):
    fields = [
        "case",
        "M",
        "engine",
        "threads",
        "cpus",
        "walks",
        "rep",
        "iters1",
        "iters2",
        "secs1",
        "secs2",
        "steady_total_per_s",
        "loadavg_before",
        "ok",
        "note",
    ]
    f, w = R.writer("c", fields)
    walks = 32
    for s in SEL12[:1] if quick else SEL12:
        cs, M = R.p1case(s["id"]), s["throughput_M"]
        for engine, fl in R.ENGINES.items():
            for threads, cpus in ({1: "0", 4: "0,2,4,6"} if quick else CPU_SETS).items():
                base = [
                    CPUBIN,
                    cs["n"],
                    cs["d"],
                    cs["w"],
                    M,
                    "-init",
                    cs["init"],
                    "-keep",
                    cs["initial"],
                    "-walks",
                    walks,
                    "-threads",
                    threads,
                ] + fl
                row = dict(case=s["id"], M=M, engine=engine, threads=threads, cpus=cpus, walks=walks)
                # Calibrate: fixed 2,000 moves per walk (the port's batch), then size runs to about 5 and 20 s.
                cal = subprocess.run(
                    [
                        "taskset",
                        "-c",
                        cpus,
                        *map(str, base + ["-seed", 1, "-iters", 2000, "-o", R.OUT / "logs/cpu.txt"]),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=3600,
                )
                r = R.parse_result(cal.stdout)
                if not r or float(r.get("secs", 0) or 0) <= 0:
                    w.writerow(dict(row, ok=0, note="calibration failed"))
                    f.flush()
                    continue
                rate = int(r["moves"]) / float(r["secs"])
                i1 = max(2000, math.ceil(rate * (1 if quick else 5) / 2000) * 2000)
                i2 = 4 * i1
                for rep in range(1, (1 if quick else 2) + 1):
                    load = cpu_load_others()
                    res = []
                    for it in (i1, i2):
                        out = subprocess.run(
                            [
                                "taskset",
                                "-c",
                                cpus,
                                *map(str, base + ["-seed", rep, "-iters", it, "-o", R.OUT / "logs/cpu.txt"]),
                            ],
                            capture_output=True,
                            text=True,
                            timeout=7200,
                        )
                        rr = R.parse_result(out.stdout)
                        res.append(
                            (int(rr.get("moves", 0)), float(rr.get("secs", 0) or 0), int(rr.get("found", 0)))
                        )
                    (m1, s1, f1), (m2, s2, f2) = res
                    ok = m1 == i1 and m2 == i2 and s2 > s1 and not (f1 or f2)
                    tot = walks * (m2 - m1) / (s2 - s1) if ok else None
                    w.writerow(
                        dict(
                            row,
                            rep=rep,
                            iters1=i1,
                            iters2=i2,
                            secs1=s1,
                            secs2=s2,
                            steady_total_per_s=f"{tot:.6g}" if tot else "",
                            loadavg_before=f"{load:.2f}",
                            ok=int(ok),
                            note="",
                        )
                    )
                    f.flush()
                    R.log(
                        f"c {s['id']} {engine} threads={threads} rep={rep}: {f'{tot:.4g}' if tot else 'INVALID'} /s "
                        f"load {load:.1f}"
                    )
    f.close()


def main():
    R.OUT = Path(sys.argv[1]).resolve()
    only = "h,k,q,a,c"
    quick = "--quick" in sys.argv
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    (R.OUT / "logs").mkdir(parents=True, exist_ok=True)
    R.LOG = open(R.OUT / "run.log", "a")
    sha = lambda b: subprocess.run(["sha256sum", str(b)], capture_output=True, text=True).stdout.split()[0]  # noqa: E731
    (R.OUT / f"provenance_{time.strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(
            dict(
                source_commit="5d525ec (origin/main)",
                bin=str(R.BIN),
                bin_sha256=sha(R.BIN),
                cpu_bin_sha256=sha(CPUBIN),
                old_bin_sha256=sha(R3.OLD),
                only=only,
                quick=quick,
                host=os.uname().nodename,
                started=time.strftime("%Y-%m-%d %H:%M:%S %Z"),
            ),
            indent=1,
        )
        + "\n"
    )
    R.log(f"start round4 only={only} quick={quick}")
    steps = {"h": R3.h, "k": R3.k, "q": R3.q, "a": a, "c": c}
    for step in only.split(","):
        R.log(f"=== {step} ===")
        try:
            steps[step](quick)
        except Exception as error:
            R.log(f"{step} FAILED: {error!r}")
    (R.OUT / "ALL_DONE").write_text(time.strftime("%Y-%m-%d %H:%M:%S %Z") + "\n")
    R.log("all done")


if __name__ == "__main__":
    main()
