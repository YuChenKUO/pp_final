#!/usr/bin/env python3
"""Paired comparison: LNS from an elite code vs LNS from the record, same entry, seed and time.

For every entry in --entries and seed s: PT+D-core runs --pt-secs from the table record R with -seed s and
-elite E (the largest legal subcode of its best walks, |E| = |R| when the walks reached cost 1). If PT
itself finds |R|+1 the pair is recorded as "pt-won" and no LNS runs. Otherwise LNS (-lns 6, falling back
to 4 on profile overflow) runs --lns-secs with -seed s from E and, separately, from R. The two LNS runs
differ only in their starting code. Every run's full output is kept; results.tsv has one row per pair.

Usage: python3 -I benchmarks/elite_pair/run.py --gpu 1 --entries benchmarks/push_policy/entries.txt \
           --seeds 1,2,3 [--pt-secs 60] [--lns-secs 60] [--out benchmarks/elite_pair/results/gpu1]
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from attempt_parse import parse  # noqa: E402


def size(path):
    m = re.search(r" M=(\d+) ", path.read_text().split("\n", 1)[0] + " ") if path.exists() else None
    return int(m[1]) if m else -1


def valid(path, M):
    ok = subprocess.run([sys.executable, "-I", str(ROOT / "src/verify.py"), str(path)], capture_output=True)
    return path.exists() and ok.returncode == 0 and size(path) == M


def run(args, env, log):
    t0 = time.time()
    r = subprocess.run(args, env=env, capture_output=True, text=True, timeout=3600)
    txt = "$ " + " ".join(args) + "\n" + r.stdout + r.stderr
    log.write_text(txt)
    return txt, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gpu", required=True)
    ap.add_argument("--entries", required=True)
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--pt-secs", type=int, default=60)
    ap.add_argument("--lns-secs", type=int, default=60)
    ap.add_argument("--table", default=str(ROOT / "data/seeds/live/table.tsv"))
    ap.add_argument("--seed-dir", default=str(ROOT / "data/seeds/live"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--bin", default=os.environ.get("BIN", str(ROOT / "bin/cwsa")))
    a = ap.parse_args()
    out = Path(a.out or ROOT / f"benchmarks/elite_pair/results/gpu{a.gpu}")
    (out / "runs").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=a.gpu)
    table = {}
    for line in open(a.table):
        n, d, w, lb, _, _, fn = line.rstrip("\n").split("\t")
        table[f"{n}.{d}.{w}"] = (int(n), int(d), int(w), int(lb), Path(a.seed_dir) / f"d{d}" / fn)
    res = out / "results.tsv"
    if not res.exists():
        res.write_text(
            "entry\tseed\tM\tpt\tpt_best_ever\telite_size\tlns_elite\tlns_record\t"
            "elite_component\trecord_component\tlns_elite_iters\tlns_record_iters\n"
        )
    done = {tuple(r.split("\t")[:2]) for r in res.read_text().splitlines()[1:]}
    for eid in Path(a.entries).read_text().split():
        n, d, w, M, rec = table[eid]
        for s in a.seeds.split(","):
            if (eid, s) in done:
                continue
            tag = f"a{eid}.{M + 1}.s{s}"
            elite, pto = out / "runs" / f"{tag}.elite", out / "runs" / f"{tag}.pt.code"
            pt_args = [
                a.bin,
                str(n),
                str(d),
                str(w),
                str(M + 1),
                "-pt",
                "0.3",
                "3.0",
                "-dcore",
                "10",
                "-init",
                str(rec),
                "-walks",
                "2048",
                "-iters",
                "1e9",
                "-restart",
                "20000",
                "-time",
                str(a.pt_secs),
                "-seed",
                s,
                "-o",
                str(pto),
                "-elite",
                str(elite),
            ]
            txt, _ = run(pt_args, env, out / "runs" / f"{tag}.pt.txt")
            p = parse(txt)
            row = {
                "pt": "WIN" if valid(pto, M + 1) else "fail",
                "pt_best_ever": p["best_ever"],
                "elite_size": size(elite),
            }
            for arm, start in (("elite", elite), ("record", rec)):
                if row["pt"] == "WIN" or row["elite_size"] != M:
                    row[f"lns_{arm}"], row[f"{arm}_component"], row[f"lns_{arm}_iters"] = "-", "", ""
                    continue
                lo = out / "runs" / f"{tag}.lns-{arm}.code"
                txt = ""
                for K in ("6", "4"):
                    t, _ = run(
                        [
                            a.bin,
                            str(n),
                            str(d),
                            str(w),
                            "2",
                            "-lns",
                            K,
                            "-time",
                            str(a.lns_secs),
                            "-seed",
                            s,
                            "-init",
                            str(start),
                            "-o",
                            str(lo),
                        ],
                        env,
                        out / "runs" / f"{tag}.lns-{arm}.K{K}.txt",
                    )
                    txt += t
                    if "profile overflow" not in t:
                        break
                q = parse(txt)
                row[f"lns_{arm}"] = "WIN" if valid(lo, M + 1) else "fail"
                row[f"{arm}_component"], row[f"lns_{arm}_iters"] = q["component"], q["lns_iters"]
            with open(res, "a") as f:
                f.write(
                    "\t".join(
                        [
                            eid,
                            s,
                            str(M),
                            *(
                                str(row[k])
                                for k in (
                                    "pt",
                                    "pt_best_ever",
                                    "elite_size",
                                    "lns_elite",
                                    "lns_record",
                                    "elite_component",
                                    "record_component",
                                    "lns_elite_iters",
                                    "lns_record_iters",
                                )
                            ),
                        ]
                    )
                    + "\n"
                )
            print(eid, s, json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
