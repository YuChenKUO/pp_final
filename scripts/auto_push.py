#!/usr/bin/env python3
"""Adaptive record pushing over many table entries, on one or more GPUs.

Each entry (n,d,w) starts from the best legal code available (ours in results/found/ if it is at least
the table value, else the table's record code) and asks bin/cwsa for M+1. After every attempt the entry
goes back into a priority queue:

- success: push again right away (M+2, ...) with the same method, since soft entries tend to keep giving;
- failure: switch to the next method (PT+D-core -> LNS -> tabu+D-core -> ...), and double the time slice
  after each full cycle of methods. Entries that failed more often wait behind fresher ones.

This combines two earlier observations: alternating methods keeps stuck entries moving, and success is
concentrated in a few soft entries, so time should follow recent success (adaptive allocation, as in
DABS-style solvers). Every found code is verified by src/verify.py before it counts.

Usage: python3 -I scripts/auto_push.py --gpus 3,0 --table data/seeds/live/table.tsv \
           --seeds data/seeds/live [--d 8,10,12,14] [--base 60] [--max-slice 960] [--hours 12]
Log: logs/auto_push.tsv (one line per attempt), state: logs/auto_push_state.json.
"""

import argparse
import heapq
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOUND = ROOT / "results/found"
LOG = ROOT / "logs/auto_push.tsv"
STATE = ROOT / "logs/auto_push_state.json"
METHODS = ["pt", "lns", "tabu"]
BIN = os.environ.get("BIN", str(ROOT / "bin/cwsa"))
ELITE = ROOT / "logs/elite"  # legal M-word codes left by failed PT/tabu runs (-elite), used by LNS
USE_ELITE = os.environ.get("ELITE", "1") == "1"


def method_args(m, n, d, w, M, seed, secs, out, K=6, elite=None):
    base = [BIN, str(n), str(d), str(w)]
    if m == "lns":
        return base + ["2", "-lns", str(K), "-time", str(secs), "-init", seed, "-o", out]
    eng = ["-pt", "0.3", "3.0"] if m == "pt" else ["-tabu"]
    return (
        base
        + [
            str(M),
            *eng,
            "-dcore",
            "10",
            "-init",
            seed,
            "-walks",
            str(walks_for(m, n, M)),
            "-iters",
            "1e9",
            "-restart",
            "20000",
            "-time",
            str(secs),
            "-o",
            out,
        ]
        + (["-elite", elite] if elite else [])
    )


def walks_for(m, n, M):
    """2048 walks, fewer for tabu at large M: its tabu memory is walks*M*n ints (keep it near 3 GB)."""
    if m != "tabu":
        return 2048
    return max(256, min(2048, int(3e9 / (4 * M * n)) // 32 * 32))


def best_found(key):
    n, d, w = key
    best = None
    for f in FOUND.glob(f"a{n}.{d}.{w}.*"):
        m = re.fullmatch(rf"a{n}\.{d}\.{w}\.(\d+)", f.name)
        if m and (best is None or int(m[1]) > best[0]):
            best = (int(m[1]), f)
    return best


def verify(path):
    r = subprocess.run(
        [sys.executable, "-I", str(ROOT / "src/verify.py"), str(path)], capture_output=True, text=True
    )
    return r.returncode == 0


class Scheduler:
    def __init__(self, entries, state, base, max_slice, deadline):
        self.lock = threading.Lock()
        self.heap = []
        self.entries = entries
        self.state = state
        self.base, self.max_slice, self.deadline = base, max_slice, deadline
        self.busy = set()
        # per (d, w) class: method -> [wins, tries], from earlier attempts in the log
        self.cls = {}
        if LOG.exists():
            for line in LOG.read_text().splitlines():
                f = line.split("\t")
                m = re.match(r"A\(\d+,(\d+),(\d+)\)", f[2]) if len(f) > 7 else None
                if m:
                    self.record((int(m[1]), int(m[2])), f[4].split("(")[0], f[7] == "WIN")
        for e in entries.values():
            s = state.setdefault(e["id"], {"fails": 0, "method": 0, "wins": 0})
            if s["fails"] == 0 and s["wins"] == 0:
                s["method"] = self.pick(e, None)
            heapq.heappush(self.heap, (self.score(e, s), e["id"]))

    def record(self, c, m, won):
        st = self.cls.setdefault(c, {x: [0, 0] for x in METHODS})
        if m in st:
            st[m][0] += won
            st[m][1] += 1

    def pick(self, e, failed):
        """Thompson sampling over methods with the entry's (d, w) class statistics (DABS-style
        adaptive selection). The method that just failed is damped, so stuck entries still alternate."""
        st = self.cls.get((e["key"][1], e["key"][2]), {})
        best, bm = -1.0, 0
        for i, m in enumerate(METHODS):
            wn, tr = st.get(m, [0, 0])
            x = random.betavariate(1 + wn, 1 + tr - wn) * (0.5 if m == failed else 1.0)
            if x > best:
                best, bm = x, i
        return bm

    @staticmethod
    def score(e, s):
        # lower = sooner: fresh, recently contributed entries first; failures push an entry back
        return s["fails"] * 10 + e["prio"] - 3 * min(s["wins"], 3)

    def next(self):
        with self.lock:
            while self.heap:
                _, eid = heapq.heappop(self.heap)
                if eid not in self.busy:
                    self.busy.add(eid)
                    return eid
            return None

    def done(self, eid, won, m=None):
        with self.lock:
            s = self.state[eid]
            e = self.entries[eid]
            if m:
                self.record((e["key"][1], e["key"][2]), m, won)
            if won:
                s["wins"] += 1
                s["fails"] = max(0, s["fails"] - 1)
            else:
                s["fails"] += 1
                s["method"] = self.pick(e, m) if m else (s["method"] + 1) % len(METHODS)
            self.busy.discard(eid)
            if self.slice(s) <= self.max_slice:
                heapq.heappush(self.heap, (self.score(self.entries[eid], s), eid))
            STATE.write_text(json.dumps(self.state, indent=1))

    def slice(self, s):
        return self.base * 2 ** (s["fails"] // len(METHODS))


def worker(gpu, sched, entries):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu))
    while time.time() < sched.deadline:
        eid = sched.next()
        if eid is None:
            return
        e = entries[eid]
        n, d, w = e["key"]
        s = sched.state[eid]
        ours = best_found(e["key"])
        if ours and ours[0] >= e["lb"]:
            M, seed = ours[0], str(ours[1])
        else:
            M, seed = e["lb"], e["seed"]
        if e["ub"] and M >= e["ub"]:
            sched.done(eid, False)
            continue
        m = METHODS[s["method"]]
        secs = min(sched.slice(s), max(10, int(sched.deadline - time.time())))
        out = FOUND / f"a{n}.{d}.{w}.{M + 1}"
        elite = ELITE / f"a{n}.{d}.{w}.{M}"
        if (
            m == "lns"
            and USE_ELITE
            and elite.exists()
            and verify(elite)
            and f" M={M} " in elite.read_text().split("\n", 1)[0]
        ):
            seed, tag = str(elite), "lns(elite)"  # repair the near-code a failed walk left behind
        else:
            tag = m
        t0 = time.time()
        txt = ""
        for K in (6, 4) if m == "lns" else (0,):
            try:
                r = subprocess.run(
                    method_args(
                        m,
                        n,
                        d,
                        w,
                        M + 1,
                        seed,
                        secs,
                        str(out),
                        K,
                        str(elite) if USE_ELITE and m != "lns" else None,
                    ),
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=secs * 3 + 300,
                )
                txt += r.stdout + r.stderr
            except subprocess.TimeoutExpired:
                txt += "TIMEOUT"
            if "profile overflow" not in txt:
                break
        el = time.time() - t0
        if tag == "lns(elite)":
            elite.unlink(missing_ok=True)  # used once; the next failed walk leaves a fresh one
        won = out.exists() and verify(out) and f" M={M + 1} " in out.read_text().split("\n", 1)[0]
        if out.exists() and not won:
            out.rename(out.with_name(out.name + ".bad"))
        info = " ".join(
            ln.strip()
            for ln in txt.splitlines()
            if re.search(r"RESULT|lns:|overflow|BUG|elite:|CUDA|too large", ln)
        )[:300]
        with sched.lock, open(LOG, "a") as f:
            f.write(
                f"{time.strftime('%m-%d %H:%M:%S')}\tgpu{gpu}\tA({n},{d},{w})\t{M}->{M + 1}\t{tag}\t{secs}s"
                f"\t{el:.0f}s\t{'WIN' if won else 'fail'}\t{info}\n"
            )
        sched.done(eid, won, m)


RECENT = {"Hu": 0, "Wu": 0, "Di": 0, "Sma": 1, "Ol": 1, "Pl": 1, "Bo": 2}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gpus", default="3")
    ap.add_argument("--table", default=str(ROOT / "data/seeds/live/table.tsv"))
    ap.add_argument("--seeds", default=str(ROOT / "data/seeds/live"))
    ap.add_argument("--d", default="8,10,12,14")
    ap.add_argument("--base", type=int, default=60)
    ap.add_argument("--max-slice", type=int, default=960)
    ap.add_argument("--hours", type=float, default=12)
    ap.add_argument("--maxM", type=int, default=20000)
    a = ap.parse_args()
    ds = {int(x) for x in a.d.split(",")}
    entries = {}
    for line in open(a.table):
        n, d, w, lb, src, ub, fn = line.rstrip("\n").split("\t")
        n, d, w, lb = int(n), int(d), int(w), int(lb)
        ub = None if ub == "-" else int(ub)
        seed = Path(a.seeds) / f"d{d}" / fn
        if d not in ds or n > 64 or lb > a.maxM or (ub and lb >= ub) or not seed.exists() or lb < 8:
            continue
        eid = f"{n}.{d}.{w}"
        gap = (ub - lb) / ub if ub else 0.5
        prio = RECENT.get(src, 3) * 5 - gap * 5 + (d - 8) * 0.5
        entries[eid] = {"id": eid, "key": (n, d, w), "lb": lb, "ub": ub, "seed": str(seed), "prio": prio}
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    LOG.parent.mkdir(exist_ok=True)
    ELITE.mkdir(exist_ok=True)
    print(f"{len(entries)} entries", flush=True)
    sched = Scheduler(entries, state, a.base, a.max_slice, time.time() + a.hours * 3600)
    ts = [threading.Thread(target=worker, args=(g, sched, entries)) for g in a.gpus.split(",")]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


if __name__ == "__main__":
    main()
