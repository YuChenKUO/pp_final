#!/usr/bin/env python3
"""Stratified GPU measurements on 12 Phase 1 instances (one per d x w-tier x M-tier stratum).

Usage: python3 -I docs/results/gpu-performance/run_strat.py OUT_DIR [--only s1,s2,...] [--quick]

Instances and targets come from scratch/gpu_perf/strat/selection.json. Throughput steps use a
target one beyond the best known size, so the search does not end early; the walk-count success
step uses the Phase 1 target. Helpers (fixed-work steady state, GPU sampling, foreign-process
checks, CPU pinning) are those of docs/results/gpu-performance/run_all.py.
  s1  walk sweep, fixed work: tabu and PT at walks 256, 1024, 2048, 4096, 16384, two repeats.
  s2  kernel variants at 2048 walks, one repeat: PT -ptk 0 / 1 / 2 -ptb 128 / 2 -ptb 256;
      tabu -noslice, -nearcap 1, -tb 128 (the default is s1 at 2048 walks).
  s3  per-method cost of 100,000 moves per walk (LNS: repairs), one job.
  s4  D-core CPU/GPU overlap, 60 s, one job: tabu+D-core and PT+D-core, synchronous
      (deterministic, as in Phase 1) versus asynchronous (time mode, -dcore 10).
  s5  nsys + solver log, tabu+D-core and PT+D-core: the Phase 1 protocol (deterministic,
      synchronous D-core, 100,000 moves and 120 s checkpoints) and time mode (asynchronous host
      clique, 120 s), for stage times and CPU/GPU overlap without a co-running job.
  s6  per-block pool enumeration work (measurement build), PT+D-core, 100,000 moves.
  s7  success versus walks: PT and PT+D-core, Phase 1 target, walks 512 / 2048 / 8192,
      seeds 1-3, 120 s time budget, via benchmarks/echols/benchmark.py with a custom manifest.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_all as R  # noqa: E402

SEL = json.loads((HERE / "strat/selection.json").read_text())["cases"]


def case_of(s):
    c = R.p1case(s["id"])
    return c


def s1(quick):
    f, w = R.writer("s1", R.STEADY_FIELDS)
    for s in SEL[:1] if quick else SEL:
        c, M = case_of(s), s["throughput_M"]
        win = (3, 12) if M < 1000 else (5, 20) if M < 4000 else (10, 30)
        for engine, flags in R.ENGINES.items():
            for walks in [256, 2048] if quick else [256, 1024, 2048, 4096, 16384]:
                row = dict(case=s["id"], M=M, engine=engine, config="default", walks=walks)
                R.steady(
                    c,
                    M,
                    walks,
                    flags,
                    win,
                    1 if quick else 2,
                    f"s1_{s['id']}_{engine}_w{walks}",
                    row,
                    w,
                    f,
                    f"s1 {s['id']} {engine} walks={walks}",
                )
    f.close()


def s2(quick):
    variants = {
        "pt": [["-ptk", "0"], ["-ptk", "1"], ["-ptk", "2", "-ptb", "128"], ["-ptk", "2", "-ptb", "256"]],
        "tabu": [["-noslice"], ["-nearcap", "1"], ["-tb", "128"]],
    }
    f, w = R.writer("s2", R.STEADY_FIELDS)
    for s in SEL[:1] if quick else SEL:
        c, M = case_of(s), s["throughput_M"]
        win = (3, 12) if M < 1000 else (5, 20) if M < 4000 else (10, 30)
        for engine, vs in variants.items():
            for v in vs:
                cfg = " ".join(v)
                row = dict(case=s["id"], M=M, engine=engine, config=cfg, walks=2048)
                R.steady(
                    c,
                    M,
                    2048,
                    R.ENGINES[engine] + v,
                    win,
                    1,
                    f"s2_{s['id']}_{engine}_{cfg.replace(' ', '')}",
                    row,
                    w,
                    f,
                    f"s2 {s['id']} {engine} {cfg}",
                )
    f.close()


def s3(quick):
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
    f, w = R.writer("s3", fields)
    work = 2000 if quick else 100000
    for s in SEL[:1] if quick else SEL:
        c = case_of(s)
        for method in [*R.METHODS, "lns"]:
            if method == "lns":
                M = s["phase1_target"]
                cmd = [
                    R.BIN,
                    c["n"],
                    c["d"],
                    c["w"],
                    M,
                    "-init",
                    c["init"],
                    "-lns",
                    "6",
                    "-deterministic",
                    "-iters",
                    work,
                    "-seed",
                    1,
                    "-o",
                    R.OUT / "logs/code.txt",
                ]
            else:
                M = s["throughput_M"]
                cmd = (
                    R.base(c, M, 2048, 1)
                    + R.METHODS[method]
                    + ["-deterministic", "-iters", work, "-o", R.OUT / "logs/code.txt"]
                )
            jobs, st = R.run_jobs([cmd], f"s3_{s['id']}_{method}", timeout=3600)
            j, r = jobs[0], jobs[0]["res"]
            row = dict(
                case=s["id"],
                n=c["n"],
                d=c["d"],
                w=c["w"],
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
            R.log(
                f"s3 {s['id']} {method}: wall {row['wall_s']} s, peak {row['peak_mem_mib']} MiB, "
                f"util {row['mean_util']}%, found={row['found']}"
            )
    f.close()


def s4(quick):
    secs = 20 if quick else 60
    dc = ["-dcore-iters", "20000", "-pool-iters", "5000", "-dtheta", "0.9"]
    configs = {
        "dcore_sync": [
            "-tabu",
            "-restart",
            "20000",
            "-deterministic",
            *dc,
            "-checkpoint-iters",
            "1",
            "-checkpoint-seconds",
            secs,
        ],
        "dcore_async": [
            "-tabu",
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
        "pt_dcore_sync": [
            "-pt",
            "0.3",
            "3.0",
            "-restart",
            "20000",
            "-deterministic",
            *dc,
            "-checkpoint-iters",
            "1",
            "-checkpoint-seconds",
            secs,
        ],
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
    fields = [
        "case",
        "M",
        "config",
        "secs",
        "moves_per_s",
        "dcore_rounds",
        "found",
        "peak_mem_mib",
        "mean_util",
        "foreign",
    ]
    f, w = R.writer("s4", fields)
    for s in SEL[:1] if quick else SEL:
        c, M = case_of(s), s["throughput_M"]
        for name, flags in configs.items():
            cmd = R.base(c, M, 2048, 1) + flags + ["-o", R.OUT / "logs/code.txt"]
            jobs, st = R.run_jobs([cmd], f"s4_{s['id']}_{name}", timeout=secs + 900)
            r = jobs[0]["res"]
            mv, sec = int(r.get("moves", 0) or 0), float(r.get("secs", 0) or 0)
            row = dict(
                case=s["id"],
                M=M,
                config=name,
                secs=secs,
                moves_per_s=f"{2048 * mv / sec:.4g}" if sec else "",
                dcore_rounds=r.get("dcore_rounds", ""),
                found=r.get("found", ""),
                peak_mem_mib=st["peak_mem_mib"],
                mean_util=st["mean_util"],
                foreign=st["foreign"],
            )
            w.writerow(row)
            f.flush()
            R.log(
                f"s4 {s['id']} {name}: {row['moves_per_s']} moves/s util {row['mean_util']}% "
                f"rounds {row['dcore_rounds']}"
            )
    f.close()


def s5(quick):
    d = R.OUT / "nsys"
    d.mkdir(exist_ok=True)
    secs = 20 if quick else 120
    dc = ["-dcore-iters", "20000", "-pool-iters", "5000", "-dtheta", "0.9"]
    methods = {
        "dcore": ["-tabu", "-restart", "20000", *dc],
        "pt_dcore": ["-pt", "0.3", "3.0", "-restart", "20000", *dc],
    }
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
    f, w = R.writer("s5", fields)
    for s in SEL[:1] if quick else SEL:
        c, M = case_of(s), s["phase1_target"]
        runs = {
            f"{m}_sync": R.base(c, M, 2048, 1)
            + fl
            + ["-deterministic", "-checkpoint-iters", 100000, "-checkpoint-seconds", secs]
            for m, fl in methods.items()
        }
        # Time mode: D-core every 10 s with the host clique search on its own thread (overlaps the
        # walk kernels). The solver log gives clique intervals; the nsys trace gives GPU busy time.
        runs["dcore_async"] = R.base(c, M, 2048, 1) + [
            "-tabu",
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
        ]
        runs["pt_dcore_async"] = R.base(c, M, 2048, 1) + [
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
        ]
        for method, cmd in runs.items():
            name = f"{s['id']}_{method}"
            foreign = R.wait_clean()
            rep = d / name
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
                str(R.CPUS[0]),
                *map(str, cmd),
                "-o",
                str(R.OUT / "logs/code.txt"),
            ]
            with open(d / f"{name}.log", "w") as lf:
                subprocess.run(
                    full,
                    cwd=R.ROOT,
                    stdout=lf,
                    stderr=subprocess.STDOUT,
                    env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"),
                    timeout=3600,
                )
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
            try:
                a = R.nsys_analyse(f"{rep}.sqlite")
            except Exception as error:
                R.log(f"s5 {name}: analysis failed {error!r}")
                continue
            foreign |= bool(R.foreign_gpu_pids())
            w.writerow(
                dict(
                    run=name,
                    **{k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in a.items()},
                    foreign=int(foreign),
                )
            )
            f.flush()
            R.log(
                f"s5 {name}: span {a['cuda_span_s']:.1f}s busy {a['gpu_busy_s']:.1f}s idle {a['gpu_idle_s']:.1f}s"
            )
    f.close()


def s6(quick):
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
    f, w = R.writer("s6", fields)
    for s in SEL[:1] if quick else SEL:
        c, M = case_of(s), s["throughput_M"]
        cmd = (
            [R.SCANBIN, *R.base(c, M, 2048, 1)[1:]]
            + R.METHODS["pt_dcore"]
            + ["-deterministic", "-iters", 40000 if quick else 100000, "-o", R.OUT / "logs/code.txt"]
        )
        jobs, st = R.run_jobs([cmd], f"s6_{s['id']}", timeout=3600)
        k = 0
        for line in jobs[0]["text"].splitlines():
            if line.startswith("SCANWORK"):
                k += 1
                v = dict(tok.split("=", 1) for tok in line.split()[1:])
                w.writerow(
                    dict(
                        case=s["id"],
                        M=M,
                        method="pt_dcore",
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
        R.log(f"s6 {s['id']}: {k} enumerations")
    f.close()


def s7(quick):
    manifest = json.loads((R.ROOT / "data/datasets/old_codes/phase1_candidates.json").read_text())
    ids = {s["id"] for s in (SEL[:1] if quick else SEL)}
    manifest["cases"] = [c for c in manifest["cases"] if c["id"] in ids]
    manifest["note"] = (
        "Stratified 12-instance subset of the Phase 1 candidates for the walk-count success sweep."
    )
    mpath = R.OUT / "s7_manifest.json"
    mpath.write_text(json.dumps(manifest, indent=1) + "\n")
    # benchmark.py resolves case inputs relative to the manifest's directory; link the codes next to it.
    codes = R.OUT / "codes"
    if not codes.exists():
        codes.symlink_to(R.ROOT / "data/datasets/old_codes/codes")
    for walks in [512] if quick else [512, 2048, 8192]:
        out = R.OUT / f"s7_walks{walks}"
        R.wait_clean()
        cmd = [
            "python3",
            "-u",
            "benchmarks/echols/benchmark.py",
            "--manifest",
            str(mpath),
            "--methods",
            "pt,pt_dcore",
            "--seeds",
            "1" if quick else "1,2,3",
            "--seconds",
            "10" if quick else "120",
            "--walks",
            str(walks),
            "--cpu-workers",
            "1",
            "--cpus",
            str(R.CPUS[0]),
            "--gpu",
            "0",
            "--out",
            str(out),
        ]
        R.log(f"s7 walks={walks}: {' '.join(cmd)}")
        with open(R.OUT / f"s7_walks{walks}.log", "w") as lf:
            rc = subprocess.run(cmd, cwd=R.ROOT, stdout=lf, stderr=subprocess.STDOUT).returncode
        R.log(f"s7 walks={walks} finished rc={rc}")


def main():
    R.OUT = Path(sys.argv[1]).resolve()
    only = "s1,s2,s3,s4,s5,s6,s7"
    quick = "--quick" in sys.argv
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    (R.OUT / "logs").mkdir(parents=True, exist_ok=True)
    R.LOG = open(R.OUT / "run.log", "a")
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=R.ROOT, capture_output=True, text=True
    ).stdout.strip()
    (R.OUT / f"provenance_{time.strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(
            dict(
                commit=commit,
                only=only,
                quick=quick,
                cpus=R.CPUS,
                selection=SEL,
                host=os.uname().nodename,
                started=time.strftime("%Y-%m-%d %H:%M:%S %Z"),
            ),
            indent=1,
        )
        + "\n"
    )
    R.log(f"start strat only={only} quick={quick}")
    steps = {"s1": s1, "s2": s2, "s3": s3, "s4": s4, "s5": s5, "s6": s6, "s7": s7}
    for step in only.split(","):
        R.log(f"=== {step} ===")
        try:
            steps[step](quick)
        except Exception as error:
            R.log(f"{step} FAILED: {error!r}")
    R.log("all done")


if __name__ == "__main__":
    main()
