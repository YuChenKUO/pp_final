#!/usr/bin/env python3
"""Time-to-solution benchmark for PT+D-core settings (DABS/LABS style: success rate and TTS per case).
Each case asks cwsa for M+1 from a fixed start code; every (case, variant, seed) is one run with a time cap.
Usage: python3 -I benchmarks/tune/run.py --gpu 2 --variants base,tlow --seeds 1,2 [--cap 90] [--par 2]
       [--bin bin/cwsa] [--out benchmarks/tune/results/<name>.tsv]
Variants are defined in VARIANTS below; results append to the TSV (reruns skip finished rows)."""

import argparse
import itertools
import os
import re
import subprocess
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PT = ["-dcore", "10", "-iters", "1e9", "-restart", "20000"]
VARIANTS = {
    "base": ["-pt", "0.3", "3.0", "-walks", "2048"] + PT,
    "tlow": ["-pt", "0.2", "2.0", "-walks", "2048"] + PT,
    "thigh": ["-pt", "0.5", "5.0", "-walks", "2048"] + PT,
    "tnarrow": ["-pt", "0.3", "1.5", "-walks", "2048"] + PT,
    "w4k": ["-pt", "0.3", "3.0", "-walks", "4096"] + PT,
    "w1k": ["-pt", "0.3", "3.0", "-walks", "1024"] + PT,
    "nodc": ["-pt", "0.3", "3.0", "-walks", "2048", "-iters", "1e9", "-restart", "20000"],
    "dc5": ["-pt", "0.3", "3.0", "-walks", "2048", "-dcore", "5", "-iters", "1e9", "-restart", "20000"],
    "norst": ["-pt", "0.3", "3.0", "-walks", "2048", "-dcore", "10", "-iters", "1e9"],
    "tabu": ["-tabu", "-walks", "1024"] + PT,
    "dth80": ["-pt", "0.3", "3.0", "-walks", "2048", "-dtheta", "0.8"] + PT,
    "dth95": ["-pt", "0.3", "3.0", "-walks", "2048", "-dtheta", "0.95"] + PT,
    "dc20": ["-pt", "0.3", "3.0", "-walks", "2048", "-dcore", "20", "-iters", "1e9", "-restart", "20000"],
    "thnr": ["-pt", "0.5", "5.0", "-walks", "2048", "-dcore", "10", "-iters", "1e9"],
    "hot": ["-pt", "1.0", "8.0", "-walks", "2048", "-dcore", "10", "-iters", "1e9"],
    "mwisbig": ["-pt", "0.3", "3.0", "-walks", "2048", "-mwis", "8", "-mwiscap", "200000"] + PT,
    "tabu2k": ["-tabu", "-walks", "2048"] + PT,
    "tabuw": ["-tabu", "-weight", "-walks", "2048"] + PT,
    "mwis": ["-pt", "0.3", "3.0", "-walks", "2048", "-mwis", "8"] + PT,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gpu", default="2")
    ap.add_argument("--variants", default="base")
    ap.add_argument("--seeds", default="1,2")
    ap.add_argument("--cap", type=int, default=90)
    ap.add_argument("--par", type=int, default=2)
    ap.add_argument("--bin", default="bin/cwsa")
    ap.add_argument("--cases", default=str(ROOT / "benchmarks/tune/cases.txt"))
    ap.add_argument("--out", default=str(ROOT / "benchmarks/tune/results/tune.tsv"))
    ap.add_argument("--extra", default="", help="extra cwsa args for every run (e.g. a new flag)")
    ap.add_argument("--tag", default="", help="suffix for the variant name in the TSV")
    a = ap.parse_args()
    cases = [l.split() for l in open(a.cases) if l.strip() and not l.startswith("#")]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for l in out.read_text().splitlines()[1:]:
            f = l.split("\t")
            done.add((f[0], f[1], f[2]))
    else:
        out.write_text("case\tvariant\tseed\tfound\tsecs\tmoves\tbest_ever\tcomponent\n")
    jobs = [
        (c, v, s)
        for c, v, s in itertools.product(cases, a.variants.split(","), a.seeds.split(","))
        if (".".join(c[:4]), v + a.tag, s) not in done
    ]
    lock = threading.Lock()
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=a.gpu)
    tmp = out.parent / "tmp"
    tmp.mkdir(exist_ok=True)

    def work():
        while True:
            with lock:
                if not jobs:
                    return
                c, v, s = jobs.pop(0)
            n, d, w, M, code = c[:5]  # code "-": search from a random start
            o = tmp / f"a{n}.{d}.{w}.{int(M) + 1}.{v}{a.tag}.{s}"
            args = [
                str(ROOT / a.bin),
                n,
                d,
                w,
                str(int(M) + 1),
                *VARIANTS[v],
                *a.extra.split(),
                *([] if code == "-" else ["-init", str(ROOT / code)]),
                "-time",
                str(a.cap),
                "-seed",
                s,
                "-o",
                str(o),
            ]
            r = subprocess.run(args, env=env, capture_output=True, text=True, timeout=a.cap * 3 + 120)
            txt = r.stdout + r.stderr
            m = re.search(
                r"RESULT found=(\d) best=(-?\d+)(?: bestEver=(-?\d+))?(?: moves=(\d+))? secs=([\d.]+)", txt
            )
            comp = "dcore" if "completed by difference core" in txt else ("walk" if m and m[1] == "1" else "")
            ok = (
                m
                and m[1] == "1"
                and o.exists()
                and subprocess.run(
                    ["python3", "-I", str(ROOT / "src/verify.py"), str(o)], capture_output=True
                ).returncode
                == 0
            )
            row = [
                ".".join(c[:4]),
                v + a.tag,
                s,
                "1" if ok else "0",
                m[5] if m else "",
                (m[4] or "") if m else "",
                (m[3] or "") if m else "",
                comp,
            ]
            with lock:
                with open(out, "a") as fp:
                    fp.write("\t".join(row) + "\n")
                print(*row, flush=True)

    ts = [threading.Thread(target=work) for _ in range(a.par)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


if __name__ == "__main__":
    main()
