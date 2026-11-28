#!/usr/bin/env python3
"""Adaptive record pushing over many table entries, on one or more GPUs.

Each entry (n,d,w) starts from the best legal code available (ours in the found dir if it is at least
the table value, else the table's record code) and asks bin/cwsa for M+1. After every attempt the entry
goes back into a priority queue:

- success: push again right away (M+2, ...) with the same method, since soft entries tend to keep giving;
- failure: pick the next method (policy "thompson": Thompson sampling over the per-(d,w) win rates of
  PT+D-core, LNS and tabu+D-core, damping the method that just failed; policy "cycle": fixed rotation
  pt -> lns -> tabu), and double the time slice after every len(METHODS) failures.
- with elite hand-off on, failed PT/tabu runs leave a legal M-word code (cwsa -elite), and the next LNS
  attempt on that entry starts from it instead of from the record.

Every found code is verified by src/verify.py and its header size checked before it counts.

Records (per --log-dir, default logs/):
- attempts/<time>_<n.d.w>_<M+1>_<method>.txt: "#META {json}" line (all decision data) + full cwsa output
- attempts.tsv: one summary line per attempt (header line first), parsed by scripts/attempt_parse.py
- classes.json: per-(d,w) wins/tries per method after every attempt (the bandit's state)
- state.json: per-entry scheduler state (resumed on restart)

Usage: python3 -I scripts/auto_push.py --gpus 3,0 [--d 8,10,12,14] [--base 60] [--max-slice 960]
           [--hours 12] [--maxM 20000] [--policy thompson|cycle] [--no-elite] [--entries FILE]
           [--found-dir results/found] [--log-dir logs] [--table ...] [--seeds ...]
--entries FILE restricts to the listed n.d.w ids (one per line), for controlled experiments; give those a
separate --found-dir (pre-filled with the same starting codes) and --log-dir.
"""

import argparse
import hashlib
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from attempt_parse import FIELDS, parse  # noqa: E402
from codes import read_code, write_code  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
METHODS = ["pt", "lns", "tabu", "xline"]
# Thompson draw multipliers. benchmarks/elite_pair (11-28): after 99 PT failures LNS won 0 times, from the
# elite or from the record, so LNS keeps a small share only.
METHOD_WEIGHT = {"lns": 0.3}
# per-d slice multiplier: d=6 walks stay in the record's basin for minutes; the first d=6 record
# (A(36,6,5) 631, 11-28) came only in a 480 s slice, after 60-240 s ones had all failed
BASE_MULT = {6: 4}
# extra cwsa flags for PT/tabu+D-core (set from --dcore-extra)
DCORE_EXTRA = []
BIN = os.environ.get("BIN", str(ROOT / "bin/cwsa"))
LEGACY_LOG = ROOT / "logs/auto_push.tsv"  # first runs (2026-11-27 18:58-21:25), class statistics only
# set in main()
FOUND = LOGDIR = ELITE = ATTEMPTS = TSV = STATE = CLASSES = None
USE_ELITE = True
RUN_INFO = {}
# found dirs of independent lineages, for the cross-lineage backbone (method "xline")
LINEAGE_GLOBS = [
    "results/found",
    "results/lineages/*",
    "benchmarks/push_policy/results/rep*/*/found",
    "benchmarks/elite_pair/results/*/found",
]


def xline_backbone(key, M, out):
    """Cross-lineage D-core (CMSA-style merge): take the best code of each lineage for this entry
    (size >= M - slack, cwsa files only, duplicates dropped); words in at least 90% of them (>= 2) form
    the backbone, ordered by frequency and kept pairwise at distance >= d. Returns (path, info) or None
    when fewer than 2 distinct codes exist."""
    n, d, w = key
    slack = max(2, M // 100)
    codes, srcs = [], []
    for g in LINEAGE_GLOBS:
        for dirp in sorted(ROOT.glob(g)):
            best = None
            for f in dirp.glob(f"a{n}.{d}.{w}.*"):
                m = re.fullmatch(rf"a{n}\.{d}\.{w}\.(\d+)", f.name)
                if m and int(m[1]) >= M - slack and (best is None or int(m[1]) > best[0]):
                    best = (int(m[1]), f)
            if best and best[1].read_text().startswith("# n="):
                c = frozenset(read_code(best[1], n, w))
                if c not in codes:
                    codes.append(c)
                    srcs.append(f"{best[1].parent.relative_to(ROOT)}:{best[0]}")
    if len(codes) < 2:  # two codes: the backbone is their intersection (path-relinking style)
        return None
    freq = {}
    for c in codes:
        for x in c:
            freq[x] = freq.get(x, 0) + 1
    theta = max(2, -(-9 * len(codes) // 10))  # ceil(0.9 k), as cwsa -dtheta: free the contested region
    cand = sorted((x for x, c in freq.items() if c >= theta), key=lambda x: (-freq[x], x))
    B = []
    for x in cand:  # words of one legal code never conflict; words of different codes may
        if len(cand) > 4000 or all(bin(x ^ y).count("1") >= d for y in B):
            B.append(x)
    write_code(out, n, d, w, B)
    return out, {"codes": len(codes), "theta": theta, "backbone": len(B), "sources": srcs}


def method_args(m, n, d, w, M, seed, secs, out, K=6, elite=None, rseed=1, walks=None):
    base = [BIN, str(n), str(d), str(w)]
    tail = ["-seed", str(rseed)]  # a fresh seed per attempt: repeated attempts must not replay
    if m == "lns":
        return base + ["2", "-lns", str(K), "-time", str(secs), "-init", seed, "-o", out] + tail
    if m == "xline":  # complete the cross-lineage backbone directly (pool + clique/MIS)
        return base + [str(M), "-complete", "-init", seed, "-time", str(secs), "-o", out] + tail
    eng = ["-tabu"] if m == "tabu" else ["-pt", "0.3", "3.0"]  # xline: PT+D-core from a backbone
    args = [str(M), *eng, "-dcore", "10", "-init", seed, "-walks", str(walks or walks_for(m, n, M))]
    args += ["-iters", "1e9", "-restart", "20000", "-time", str(secs), "-o", out] + DCORE_EXTRA
    return base + args + (["-elite", elite] if elite else []) + tail


def walks_for(m, n, M, free_mib=None):
    """2048 walks, fewer for tabu at large M: its tabu memory is walks*M*n ints. Keep it near 3 GB, and
    under half of the GPU's free memory (other users' jobs share the GPUs; v6 tabu hit OOM at 2.7 GB free)."""
    if m != "tabu":
        return 2048
    budget = 3e9 if free_mib is None else min(3e9, free_mib * 2**20 / 2)
    return max(128, min(2048, int(budget / (4 * M * n)) // 32 * 32))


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


def header_size(path):
    m = re.search(r" M=(\d+) ", path.read_text().split("\n", 1)[0] + " ")
    return int(m[1]) if m else -1


def gpu_load(gpu):
    """Utilisation, memory used and number of other users' processes on this GPU right now."""
    try:
        q = subprocess.run(
            [
                "nvidia-smi",
                "-i",
                str(gpu),
                "--query-gpu=utilization.gpu,memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=20,
        ).stdout.strip()
        util, mem, free = (int(x) for x in q.split(","))
        pids = subprocess.run(
            ["nvidia-smi", "-i", str(gpu), "--query-compute-apps=pid", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=20,
        ).stdout.split()
        others = 0
        for p in pids:
            try:
                others += os.stat(f"/proc/{p}").st_uid != os.getuid()
            except OSError:
                others += 1  # not visible to us: another user's
        return {"util": util, "mem_mib": mem, "free_mib": free, "others": others}
    except Exception as ex:  # nvidia-smi missing or busy: record that, never stop the search
        return {"error": str(ex)[:80]}


class Scheduler:
    def __init__(self, entries, state, base, max_slice, deadline, policy):
        self.lock = threading.Lock()
        self.heap = []
        self.entries = entries
        self.state = state
        self.base, self.max_slice, self.deadline, self.policy = base, max_slice, deadline, policy
        self.busy = set()
        # per (d, w) class: method -> [wins, tries], from earlier attempts
        self.cls = {}
        if policy == "thompson":
            self.load_stats()
        for e in entries.values():
            s = state.setdefault(e["id"], {"fails": 0, "method": 0, "wins": 0})
            s["d"] = e["key"][1]
            if s["fails"] == 0 and s["wins"] == 0:
                s["method"], s["probs"] = self.pick(e, None)
            heapq.heappush(self.heap, (self.score(e, s), e["id"]))

    def load_stats(self):
        # the record-push run learns from all its history; a controlled run (own --log-dir) starts
        # from flat priors and learns only from its own attempts
        if LOGDIR == ROOT / "logs" and LEGACY_LOG.exists():
            for line in LEGACY_LOG.read_text().splitlines():
                f = line.split("\t")
                m = re.match(r"A\(\d+,(\d+),(\d+)\)", f[2]) if len(f) > 7 else None
                if m:
                    self.record((int(m[1]), int(m[2])), f[4].split("(")[0], f[7] == "WIN")
        if TSV.exists():
            lines = TSV.read_text().splitlines()
            if lines:
                cols = lines[0].split("\t")
                for line in lines[1:]:
                    r = dict(zip(cols, line.split("\t")))
                    self.record((int(r["d"]), int(r["w"])), r["method"], r["result"] == "WIN")

    def record(self, c, m, won):
        st = self.cls.setdefault(c, {x: [0, 0] for x in METHODS})
        if m in st:
            st[m][0] += won
            st[m][1] += 1

    def pick(self, e, failed):
        """Returns (method index, estimated choice probabilities). thompson: sample Beta(1+wins,
        1+losses) per method of the entry's (d, w) class, damp the method that just failed by 0.5, take
        the max (DABS-style adaptive selection); cycle: next method in the fixed rotation."""
        if self.policy == "cycle":
            i = 0 if failed is None else (METHODS.index(failed) + 1) % len(METHODS)
            return i, {m: float(j == i) for j, m in enumerate(METHODS)}
        st = self.cls.get((e["key"][1], e["key"][2]), {})
        # the entry's own record counts on top of its class (A(46,8,8): tabu 125 wins there, but after one
        # tabu failure the class-level draw sent it to PT/xline)
        own = self.state.get(e["id"], {}).get("mstats", {})

        def draw():
            best, bm = -1.0, 0
            for i, m in enumerate(METHODS):
                wn, tr = st.get(m, [0, 0])
                ow, ot = own.get(m, [0, 0])
                wn, tr = wn + ow, tr + ot
                x = random.betavariate(1 + wn, 1 + tr - wn) * (0.5 if m == failed else 1.0)
                x *= METHOD_WEIGHT.get(m, 1.0)
                if x > best:
                    best, bm = x, i
            return bm

        counts = [0] * len(METHODS)
        for _ in range(2000):
            counts[draw()] += 1
        return draw(), {m: round(c / 2000, 3) for m, c in zip(METHODS, counts)}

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

    def done(self, eid, won, m=None, best_ever=None):
        with self.lock:
            s = self.state[eid]
            if m and m not in s.setdefault("tried", []):
                s["tried"].append(m)
            if m:
                ms = s.setdefault("mstats", {}).setdefault(m, [0, 0])
                ms[0] += won
                ms[1] += 1
            if best_ever not in (None, ""):
                s["be"] = int(best_ever)
            e = self.entries[eid]
            if m:
                self.record((e["key"][1], e["key"][2]), m, won)
            if won:
                s["wins"] += 1
                s["fails"] = max(0, s["fails"] - 1)
            else:
                s["fails"] += 1
                s["method"], s["probs"] = self.pick(e, m) if m else ((s["method"] + 1) % len(METHODS), {})
            self.busy.discard(eid)
            if self.slice(s) <= self.max_slice:
                heapq.heappush(self.heap, (self.score(self.entries[eid], s), eid))
            STATE.write_text(json.dumps(self.state, indent=1))
            CLASSES.write_text(
                json.dumps({f"{c[0]},{c[1]}": v for c, v in sorted(self.cls.items())}, indent=1)
            )

    def slice(self, s):
        return self.base * 2 ** (s["fails"] // len(METHODS))

    def run_slice(self, s):
        """The time actually given: 4x for promising entries (won before, or the last PT/tabu attempt
        reached cost <= 1), capped at max_slice. Retirement still uses slice()."""
        boost = 4 if s.get("wins", 0) > 0 or s.get("be", 99) <= 1 else 1
        boost *= BASE_MULT.get(s.get("d"), 1)
        return min(self.slice(s) * boost, max(self.max_slice, self.slice(s)))


TSV_META = ["time", "gpu", "bin", "n", "d", "w", "from", "to", "method", "seed_src", "slice", "elapsed"]
TSV_COLS = (
    TSV_META
    + ["gpu_util0", "gpu_others0", "gpu_others1", "probs", "xline_codes", "xline_backbone", "file"]
    + FIELDS
)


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
            M, seed, src = ours[0], str(ours[1]), "ours"
        else:
            M, seed, src = e["lb"], e["seed"], "table"
        if e["ub"] and M >= e["ub"]:
            sched.done(eid, False)
            continue
        m = METHODS[s["method"]]
        # coverage first: every entry gets one PT and one tabu attempt before the bandit decides
        # (11-28: 199 of 408 entries had never run tabu; A(46,8,8) then gave +125 to its first tabu runs)
        missing = [x for x in ("pt", "tabu") if x not in s.setdefault("tried", [])]
        if missing:
            m = missing[0]
        secs = min(sched.run_slice(s), max(10, int(sched.deadline - time.time())))
        out = FOUND / f"a{n}.{d}.{w}.{M + 1}"
        elite = ELITE / f"a{n}.{d}.{w}.{M}"
        if m == "lns" and USE_ELITE and elite.exists() and verify(elite) and header_size(elite) == M:
            seed, src = str(elite), "elite"  # repair the near-code a failed walk left behind
        xinfo = None
        if m == "xline":
            (LOGDIR / "xline").mkdir(exist_ok=True)
            got = xline_backbone(e["key"], M, LOGDIR / "xline" / f"a{n}.{d}.{w}.{M}.bb")
            if got:
                seed, xinfo = str(got[0]), got[1]
                src = "xline"
            else:
                m = "pt"  # fewer than 2 lineages: plain PT+D-core, counted as pt
        stamp = time.strftime("%m%d-%H%M%S")
        rseed = random.randrange(1, 2**31)
        meta = {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "gpu": gpu,
            "bin": RUN_INFO["bin"],
            "commit": RUN_INFO["commit"],
            "policy": sched.policy,
            "n": n,
            "d": d,
            "w": w,
            "from": M,
            "to": M + 1,
            "method": m,
            "seed_src": src,
            "seed": seed,
            "slice": secs,
            "rseed": rseed,
            "walks": "",
            "entry_fails": s["fails"],
            "entry_wins": s["wins"],
            "probs": s.get("probs", {}),
            "class_stats": sched.cls.get((d, w), {}),
            "gpu_load_start": gpu_load(gpu),
            "xline": xinfo or {},
        }
        if m not in ("lns", "xline"):
            meta["walks"] = walks_for(m, n, M + 1, meta["gpu_load_start"].get("free_mib"))
        t0 = time.time()
        txt = ""
        for K in (6, 4) if m == "lns" else (0,):
            args = method_args(
                m,
                n,
                d,
                w,
                M + 1,
                seed,
                secs,
                str(out),
                K,
                str(elite) if USE_ELITE and m not in ("lns", "xline") else None,
                rseed,
                meta["walks"] or None,
            )
            txt += "$ " + " ".join(args) + "\n"
            try:
                r = subprocess.run(args, env=env, capture_output=True, text=True, timeout=secs * 3 + 300)
                txt += r.stdout + r.stderr
            except subprocess.TimeoutExpired:
                txt += "TIMEOUT\n"
            if "profile overflow" not in txt:
                break
        el = time.time() - t0
        meta["elapsed"] = round(el, 1)
        meta["gpu_load_end"] = gpu_load(gpu)
        if src == "elite":
            elite.unlink(missing_ok=True)  # used once; the next failed walk leaves a fresh one
        won = out.exists() and verify(out) and header_size(out) == M + 1
        if out.exists() and not won:
            out.rename(out.with_name(out.name + ".bad"))
        r = parse(txt)
        r["result"] = "WIN" if won else "fail"  # the driver's own verification decides
        f = ATTEMPTS / f"{stamp}_{n}.{d}.{w}_{M + 1}_{m}{'-' + src if src in ('elite', 'xline') else ''}.txt"
        f.write_text("#META " + json.dumps(meta) + "\n" + txt)
        row = {
            **meta,
            **r,
            "gpu_util0": meta["gpu_load_start"].get("util", ""),
            "gpu_others0": meta["gpu_load_start"].get("others", ""),
            "gpu_others1": meta["gpu_load_end"].get("others", ""),
            "probs": ",".join(f"{k}:{v}" for k, v in meta["probs"].items()),
            "xline_codes": meta["xline"].get("codes", ""),
            "xline_backbone": meta["xline"].get("backbone", ""),
            "file": f.name,
        }
        with sched.lock:
            new = not TSV.exists()
            if not new and TSV.open().readline().rstrip("\n").split("\t") != list(TSV_COLS):
                TSV.rename(TSV.with_suffix(f".{time.strftime('%m%d-%H%M%S')}.tsv"))  # columns changed
                new = True
            with open(TSV, "a") as fp:
                if new:
                    fp.write("\t".join(TSV_COLS) + "\n")
                fp.write("\t".join(str(row.get(c, "")) for c in TSV_COLS) + "\n")
        sched.done(eid, won, m, r.get("best_ever") if m in ("pt", "tabu") else None)


RECENT = {"Hu": 0, "Wu": 0, "Di": 0, "Sma": 1, "Ol": 1, "Pl": 1, "Bo": 2}


def main():
    global FOUND, LOGDIR, ELITE, ATTEMPTS, TSV, STATE, CLASSES, USE_ELITE
    ap = argparse.ArgumentParser()
    ap.add_argument("--gpus", default="3")
    ap.add_argument("--table", default=str(ROOT / "data/seeds/live/table.tsv"))
    ap.add_argument("--seeds", default=str(ROOT / "data/seeds/live"))
    ap.add_argument("--d", default="8,10,12,14")
    ap.add_argument("--base", type=int, default=60)
    ap.add_argument("--max-slice", type=int, default=960)
    ap.add_argument("--hours", type=float, default=12)
    ap.add_argument("--maxM", type=int, default=20000)
    ap.add_argument("--policy", choices=["thompson", "cycle"], default="thompson")
    ap.add_argument("--no-elite", action="store_true")
    ap.add_argument("--entries", help="file of n.d.w ids to restrict to")
    ap.add_argument("--found-dir", default=str(ROOT / "results/found"))
    ap.add_argument("--log-dir", default=str(ROOT / "logs"))
    ap.add_argument("--seed", type=int, default=None, help="random seed of the scheduler")
    ap.add_argument("--dcore-extra", default="", help="extra cwsa flags for PT/tabu+D-core, e.g. '-mwis 8'")
    ap.add_argument("--lns-weight", type=float, default=0.3, help="Thompson draw multiplier for LNS")
    a = ap.parse_args()
    DCORE_EXTRA[:] = a.dcore_extra.split()
    METHOD_WEIGHT["lns"] = a.lns_weight
    if a.seed is not None:
        random.seed(a.seed)
    FOUND, LOGDIR = Path(a.found_dir), Path(a.log_dir)
    ELITE, ATTEMPTS = LOGDIR / "elite", LOGDIR / "attempts"
    TSV, STATE, CLASSES = LOGDIR / "attempts.tsv", LOGDIR / "state.json", LOGDIR / "classes.json"
    if LOGDIR == ROOT / "logs" and not STATE.exists() and (ROOT / "logs/auto_push_state.json").exists():
        (ROOT / "logs/auto_push_state.json").rename(STATE)  # older name
    USE_ELITE = not a.no_elite
    for p in (FOUND, ELITE, ATTEMPTS):
        p.mkdir(parents=True, exist_ok=True)
    RUN_INFO["bin"] = f"{Path(BIN).name}:{hashlib.sha1(Path(BIN).read_bytes()).hexdigest()[:10]}"
    RUN_INFO["commit"] = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    only = set(Path(a.entries).read_text().split()) if a.entries else None
    ds = {int(x) for x in a.d.split(",")}
    entries = {}
    for line in open(a.table):
        n, d, w, lb, src, ub, fn = line.rstrip("\n").split("\t")
        n, d, w, lb = int(n), int(d), int(w), int(lb)
        ub = None if ub == "-" else int(ub)
        seed = Path(a.seeds) / f"d{d}" / fn
        eid = f"{n}.{d}.{w}"
        if only is not None and eid not in only:
            continue
        if d not in ds or n > 64 or lb > a.maxM or (ub and lb >= ub) or not seed.exists() or lb < 8:
            continue
        gap = (ub - lb) / ub if ub else 0.5
        prio = RECENT.get(src, 3) * 5 - gap * 5 + (d - 8) * 0.5
        entries[eid] = {"id": eid, "key": (n, d, w), "lb": lb, "ub": ub, "seed": str(seed), "prio": prio}
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    tried = LOGDIR / "tried.json"  # methods each entry has run, from older logs (written once by hand)
    if tried.exists():
        for eid, ms in json.loads(tried.read_text()).items():
            if eid in state:
                state[eid]["tried"] = sorted(set(state[eid].get("tried", [])) | set(ms))
    print(
        f"{len(entries)} entries, policy {a.policy}, elite {'on' if USE_ELITE else 'off'}, "
        f"bin {RUN_INFO['bin']}, commit {RUN_INFO['commit']}",
        flush=True,
    )
    sched = Scheduler(entries, state, a.base, a.max_slice, time.time() + a.hours * 3600, a.policy)
    ts = [threading.Thread(target=worker, args=(g, sched, entries)) for g in a.gpus.split(",")]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


if __name__ == "__main__":
    main()
