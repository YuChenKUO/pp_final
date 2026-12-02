#!/usr/bin/env python3
"""GPU performance measurements, round 3: kernel breakdown, plain-engine rates and the D-core pipeline.

Usage: python3 -I docs/results/gpu-performance/run_round3.py OUT_DIR [--only h,k,q,p] [--quick]

Runs on the current bin/cwsa (with -clique-budget and -dcore-overlap), one job on an otherwise idle GPU,
host work pinned to one P-core (plus a second P-core for the overlapped clique thread). Instances come
from docs/results/gpu-performance/strat: selection.json (12, one per stratum) and selection23.json (23, two per
stratum where possible). Helpers come from run_all.py.
  h  hardware and software description (CPU, GPU, driver, compilers).
  k  tabu optimisation breakdown and kernel variants, 12 instances, three repeats, fixed work without
     -deterministic (so the pre-optimisation binary built from f838dab^ runs the same protocol):
     tabu: pre-f838dab, -tb 128 -noslice, -tb 128, default, -tb 512, -nearcap 1, -noslice;
     PT: -ptk 0, -ptk 1, -ptk 2 -ptb 64/128/256, -ptk 3 -ptb 256. Throughput target (best known + 1).
  q  plain tabu and PT steps/s, 23 instances x seeds 1,2, Phase 1 target, deterministic, 60 s.
  p  D-core pipeline, 23 instances x seeds 1,2 x {tabu, PT}+D-core x {sync, overlap} x clique budget
     {1e7, 1e6}, Phase 1 protocol (100,000 steps and 300 s checkpoints, D-core every 20,000 steps),
     under nsys (CUDA trace). Records GPU busy/idle, kernel times, CPU-wait time (dcore wait), rounds,
     clique nodes, completions and success.
At the end it writes OUT_DIR/ALL_DONE, which ncu_round*.sh waits for.
"""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_all as R  # noqa: E402

SEL12 = json.loads((HERE / "strat/selection.json").read_text())["cases"]
SEL23 = json.loads((HERE / "strat/selection23.json").read_text())["cases"]
OLD = R.ROOT / "scratch/gpu_perf/bin/cwsa_pre_f838dab"
CLIQUE_CPUS = "4,12"  # P-core 2 and P-core 6: solver thread and clique thread on different cores


def window(M):
    return (3, 12) if M < 1000 else (5, 20) if M < 4000 else (10, 30)


def steady_nd(binary, case, M, flags, windows, reps, tag, row, w, f, label):
    """Like run_all.steady, but fixed -iters without -deterministic and with a chosen binary."""
    t1, t2 = windows
    cal = (
        [binary, *R.base(case, M, 2048, 1)[1:]]
        + flags
        + ["-iters", "1e12", "-time", t1, "-o", R.OUT / "logs/code.txt"]
    )
    jobs, _ = R.run_jobs([cal], f"{tag}_cal", timeout=t1 + 900)
    r = jobs[0]["res"]
    if not r or int(r.get("moves", 0)) <= 0:
        err = jobs[0]["text"].strip().splitlines()[:1] or ["no output"]
        w.writerow(dict(row, ok=0, note=f"calibration failed: {err[0][:140]}"))
        f.flush()
        R.log(f"{label}: calibration failed ({err[0][:140]})")
        return
    i1 = max(1000, int(r["moves"]) // 1000 * 1000)
    i2 = i1 * (t2 // t1)
    for rep in range(1, reps + 1):
        res, foreign, found, peak, util = [], 0, 0, None, None
        for it in (i1, i2):
            cmd = (
                [binary, *R.base(case, M, 2048, rep)[1:]]
                + flags
                + ["-iters", it, "-o", R.OUT / "logs/code.txt"]
            )
            jobs, st = R.run_jobs([cmd], f"{tag}_r{rep}_i{it}", timeout=8 * t2 + 900)
            rr = jobs[0]["res"]
            res.append((int(rr.get("moves", 0)), float(rr.get("secs", 0) or 0)))
            foreign |= st["foreign"]
            found |= int(rr.get("found", 0))
            if it == i2:
                peak, util = st["peak_mem_mib"], st["mean_util"]
        (m1, s1), (m2, s2) = res
        ok = m1 == i1 and m2 == i2 and s2 > s1 and not found
        rate = 2048 * (m2 - m1) / (s2 - s1) if ok else None
        w.writerow(
            dict(
                row,
                rep=rep,
                iters1=i1,
                iters2=i2,
                secs1=s1,
                secs2=s2,
                steady_total_per_s=f"{rate:.6g}" if rate else "",
                steady_per_walk_per_s=f"{rate / 2048:.6g}" if rate else "",
                peak_mem_mib=peak,
                mean_util=util,
                found=found,
                foreign=foreign,
                ok=int(ok),
                note="",
            )
        )
        f.flush()
        R.log(f"{label} rep={rep}: {f'{rate:.4g}' if rate else 'INVALID'} /s foreign={foreign}")


def h(quick):
    cmds = {
        "lscpu": ["lscpu"],
        "nvidia-smi": ["nvidia-smi", "-q", "-d", "CLOCK,MEMORY,COMPUTE"],
        "nvidia-smi-L": ["nvidia-smi", "-L"],
        "nvcc": ["/usr/local/cuda/bin/nvcc", "--version"],
        "g++": ["g++", "--version"],
        "uname": ["uname", "-a"],
        "free": ["free", "-g"],
    }
    with open(R.OUT / "hardware.txt", "w") as out:
        for name, cmd in cmds.items():
            out.write(f"===== {name}\n")
            out.write(subprocess.run(cmd, capture_output=True, text=True).stdout)
    R.log("h written")


def k(quick):
    tabu = {
        "pre-f838dab": (OLD, []),
        "-tb 128 -noslice": (R.BIN, ["-tb", "128", "-noslice"]),
        "-tb 128": (R.BIN, ["-tb", "128"]),
        "default": (R.BIN, []),
        "-tb 512": (R.BIN, ["-tb", "512"]),
        "-nearcap 1": (R.BIN, ["-nearcap", "1"]),
        "-noslice": (R.BIN, ["-noslice"]),
    }
    pt = {
        "-ptk 0": ["-ptk", "0"],
        "-ptk 1": ["-ptk", "1"],
        "-ptk 2 -ptb 64": ["-ptk", "2", "-ptb", "64"],
        "-ptk 2 -ptb 128": ["-ptk", "2", "-ptb", "128"],
        "-ptk 2 -ptb 256": ["-ptk", "2", "-ptb", "256"],
        "-ptk 3 -ptb 256": ["-ptk", "3", "-ptb", "256"],
    }
    fields = R.STEADY_FIELDS + ["binary"]
    f, w = R.writer("k", fields)
    for s in SEL12[:1] if quick else SEL12:
        c, M = R.p1case(s["id"]), s["throughput_M"]
        win = (2, 4) if quick else window(M)
        reps = 1 if quick else 3
        for cfg, (binary, fl) in tabu.items():
            row = dict(case=s["id"], M=M, engine="tabu", config=cfg, walks=2048, binary=Path(binary).name)
            steady_nd(
                binary,
                c,
                M,
                R.ENGINES["tabu"] + fl,
                win,
                reps,
                f"k_{s['id']}_tabu_{cfg.replace(' ', '')}",
                row,
                w,
                f,
                f"k {s['id']} tabu {cfg}",
            )
        for cfg, fl in pt.items():
            row = dict(case=s["id"], M=M, engine="pt", config=cfg, walks=2048, binary="cwsa")
            steady_nd(
                R.BIN,
                c,
                M,
                R.ENGINES["pt"] + fl,
                win,
                reps,
                f"k_{s['id']}_pt_{cfg.replace(' ', '')}",
                row,
                w,
                f,
                f"k {s['id']} pt {cfg}",
            )
    f.close()


ENGINE_FLAGS = {"tabu": ["-tabu", "-restart", "20000"], "pt": ["-pt", "0.3", "3.0", "-restart", "20000"]}


def q(quick):
    secs = 10 if quick else 60
    fields = [
        "case",
        "M",
        "engine",
        "seed",
        "secs",
        "moves",
        "steps_per_s_per_walk",
        "found",
        "peak_mem_mib",
        "mean_util",
        "foreign",
    ]
    f, w = R.writer("q", fields)
    for s in SEL23[:1] if quick else SEL23:
        c, M = R.p1case(s["id"]), s["phase1_target"]
        for engine, fl in ENGINE_FLAGS.items():
            for seed in (1,) if quick else (1, 2):
                cmd = (
                    R.base(c, M, 2048, seed)
                    + fl
                    + [
                        "-deterministic",
                        "-checkpoint-iters",
                        1,
                        "-checkpoint-seconds",
                        secs,
                        "-o",
                        R.OUT / "logs/code.txt",
                    ]
                )
                jobs, st = R.run_jobs([cmd], f"q_{s['id']}_{engine}_s{seed}", timeout=secs + 900)
                r = jobs[0]["res"]
                mv, sec = int(r.get("moves", 0) or 0), float(r.get("secs", 0) or 0)
                w.writerow(
                    dict(
                        case=s["id"],
                        M=M,
                        engine=engine,
                        seed=seed,
                        secs=sec,
                        moves=mv,
                        steps_per_s_per_walk=f"{mv / sec:.6g}" if sec else "",
                        found=r.get("found", ""),
                        peak_mem_mib=st["peak_mem_mib"],
                        mean_util=st["mean_util"],
                        foreign=st["foreign"],
                    )
                )
                f.flush()
                R.log(
                    f"q {s['id']} {engine} s{seed}: {mv / sec if sec else 0:.0f} steps/s/walk found={r.get('found')}"
                )
    f.close()


def parse_pipeline_log(text):
    waits = [float(x) for x in re.findall(r"dcore wait ([\d.]+)s", text)]
    # Synchronous rounds: span from the round start to its result line (walks are stopped meanwhile).
    spans = [float(a) - float(b) for a, b in re.findall(r"dcore ([\d.]+)s \(started ([\d.]+)s\)", text)]
    nodes = [int(x) for x in re.findall(r"dcore clique nodes (\d+)", text)]
    cp = re.search(r"CHECKPOINT work_done=(\d+) search_seconds=([\d.]+) exhausted=([01])", text)
    res = R.parse_result(text)
    return dict(
        moves=res.get("moves", ""),
        found=res.get("found", ""),
        dcore_rounds=res.get("dcore_rounds", ""),
        completed_by_core=int("completed by difference core" in text),
        completed_gpu_heuristic=int("GPU pool search found it" in text),
        cpu_wait_s=f"{sum(waits):.3f}",
        round_span_s=f"{sum(spans):.1f}",
        wait_events=len(waits),
        max_wait_s=f"{max(waits, default=0):.3f}",
        clique_rounds=len(nodes),
        clique_nodes_total=sum(nodes),
        clique_budget_hits=text.count("budget hit, lower"),
        backbone_dead=text.count("backbone dead"),
        enum_unavailable=text.count("pool enumeration unavailable"),
        search_seconds=cp.group(2) if cp else "",
        work_done=cp.group(1) if cp else "",
    )


def p(quick):
    d = R.OUT / "nsys"
    d.mkdir(exist_ok=True)
    secs = 20 if quick else 300
    work = 20000 if quick else 100000
    configs = {
        "sync_1e7": ["-clique-budget", "10000000"],
        "sync_1e6": ["-clique-budget", "1000000"],
        "overlap_1e7": ["-dcore-overlap", "-clique-budget", "10000000"],
        "overlap_1e6": ["-dcore-overlap", "-clique-budget", "1000000"],
    }
    dc = [
        "-deterministic",
        "-dcore-iters",
        "20000",
        "-pool-iters",
        "5000",
        "-dtheta",
        "0.9",
        "-checkpoint-iters",
        work,
        "-checkpoint-seconds",
        secs,
    ]
    fields = [
        "case",
        "M",
        "engine",
        "config",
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
        "moves",
        "work_done",
        "search_seconds",
        "found",
        "dcore_rounds",
        "completed_by_core",
        "completed_gpu_heuristic",
        "cpu_wait_s",
        "round_span_s",
        "wait_events",
        "max_wait_s",
        "clique_rounds",
        "clique_nodes_total",
        "clique_budget_hits",
        "backbone_dead",
        "enum_unavailable",
        "foreign",
        "rc",
    ]
    f, w = R.writer("p", fields)
    walk_names = ("tabuKernel", "annealKernel", "ptWarpKernel", "ptBlockKernel", "ptSmemKernel")
    for s in SEL23[:1] if quick else SEL23:
        c, M = R.p1case(s["id"]), s["phase1_target"]
        for seed in (1,) if quick else (1, 2):
            for engine, fl in ENGINE_FLAGS.items():
                for name, cf in configs.items():
                    tag = f"{s['id']}_{engine}_{name}_s{seed}"
                    foreign = R.wait_clean()
                    cmd = R.base(c, M, 2048, seed) + fl + dc + cf + ["-o", R.OUT / "logs/code.txt"]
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
                        CLIQUE_CPUS,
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
                                timeout=2400,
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
                        case=s["id"], M=M, engine=engine, config=name, seed=seed, wall_s=f"{wall:.2f}", rc=rc
                    )
                    try:
                        a = R.nsys_analyse(f"{rep}.sqlite")
                        ks = a["kernels_s"]
                        row.update(
                            cuda_span_s=f"{a['cuda_span_s']:.3f}",
                            gpu_busy_s=f"{a['gpu_busy_s']:.3f}",
                            gpu_idle_s=f"{a['gpu_idle_s']:.3f}",
                            walk_kernel_s=f"{sum(v for k_, v in ks.items() if k_ in walk_names):.3f}",
                            scan_kernel_s=f"{ks.get('scanKernel', 0):.3f}",
                            pool_kernel_s=f"{ks.get('poolStep', 0) + ks.get('poolInit', 0):.3f}",
                            memcpy_s=f"{sum(t for t, _ in a['memcpy_s_bytes'].values()):.3f}",
                            init_s=a["init_to_first_walk_kernel_s"],
                        )
                    except Exception as error:
                        R.log(f"p {tag}: nsys analysis failed {error!r}")
                    row.update(parse_pipeline_log((d / f"{tag}.log").read_text(errors="replace")))
                    foreign |= bool(R.foreign_gpu_pids())
                    row["foreign"] = int(foreign)
                    # keep the sqlite (small) and drop the raw report to save space
                    Path(f"{rep}.nsys-rep").unlink(missing_ok=True)
                    w.writerow(row)
                    f.flush()
                    R.log(
                        f"p {tag}: wall {wall:.0f}s busy {row.get('gpu_busy_s')} wait {row['cpu_wait_s']}s "
                        f"found={row['found']} rounds={row['dcore_rounds']}"
                    )
    f.close()


def main():
    R.OUT = Path(sys.argv[1]).resolve()
    only = "h,k,q,p"
    quick = "--quick" in sys.argv
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    (R.OUT / "logs").mkdir(parents=True, exist_ok=True)
    R.LOG = open(R.OUT / "run.log", "a")
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=R.ROOT, capture_output=True, text=True
    ).stdout.strip()
    sha = lambda b: subprocess.run(["sha256sum", str(b)], capture_output=True, text=True).stdout.split()[0]  # noqa: E731
    (R.OUT / f"provenance_{time.strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(
            dict(
                commit=commit,
                bin_sha256=sha(R.BIN),
                old_bin_sha256=sha(OLD),
                only=only,
                quick=quick,
                host=os.uname().nodename,
                started=time.strftime("%Y-%m-%d %H:%M:%S %Z"),
            ),
            indent=1,
        )
        + "\n"
    )
    R.log(f"start round3 only={only} quick={quick}")
    steps = {"h": h, "k": k, "q": q, "p": p}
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
