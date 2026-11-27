#!/usr/bin/env python3
"""Parse one bin/cwsa run (its full stdout+stderr) into a summary record.

Used by scripts/auto_push.py for the attempts.tsv summary, and on its own to re-parse the saved
attempt files when a new statistic is wanted:

    python3 -I scripts/attempt_parse.py logs/attempts/*.txt > attempts_reparsed.tsv

Each attempt file starts with one line "#META {json}" (the driver's decision data), then the raw output.

Fields:
- result: WIN / fail (from RESULT found=)
- component: which part produced the code (the DABS Table VI question)
    walk           a walk reached cost 0 by itself
    dcore-backbone the backbone alone was already a code
    dcore-gpu      D-core GPU pool heuristic completed it
    dcore-host     D-core exact clique (MCQ) on the host completed it
    dcore-mwis     D-core MIS local search on the host completed it
    lns-K-for-K+1  LNS exact exchange
    xline-gpu / xline-clique / xline-mwis / xline-backbone  cwsa -complete on a cross-lineage backbone
- complete: "backbone/need/pool" of a -complete run
- best, best_ever: final / lowest cost (search methods)
- dcore_rounds, dcore_dead, dcore_completed and per-round "backbone/need/pool/clique/kind" (kind = exact,
  budget, mwis, gpu, too-large), last 8 rounds
- lns_iters, lns_skipped, lns_budget_hit, profile histogram
- cuda_error, timeout, too_large
"""

import json
import re
import sys

DCORE_HOST = re.compile(
    r"dcore [\d.]+s \(started [\d.]+s\): theta ([\d.]+), (\d+) elite \(best (\d+)\.\.(\d+)\), "
    r"backbone (\d+), need (-?\d+), pool (\d+), clique (\d+) \((exact|budget hit, lower bound|mwis heuristic)\)"
    r"(.*)$"
)
DCORE_GPU = re.compile(
    r"dcore [\d.]+s: theta [\d.]+, backbone (\d+), need (\d+), pool (\d+): GPU pool search found it"
)
DCORE_BIG = re.compile(r"dcore [\d.]+s: theta [\d.]+, backbone (\d+), pool (\d+) too large for exact clique")
DCORE_BB = re.compile(r"dcore [\d.]+s: backbone of (\d+) words is already a code")
RESULT = re.compile(
    r"RESULT found=(\d) best=(-?\d+)(?: bestEver=(-?\d+))?(?: moves=(\d+))?(?: secs=([\d.]+))?(.*)"
)
LNS_WIN = re.compile(r"lns: (\d+)-for-(\d+) exchange after (\d+) iterations")
LNS_END = re.compile(
    r"lns: (\d+) iterations in [\d.]+s \((\d+) pools > \d+ skipped, (\d+) hit the node budget\)"
)
COMPLETE_POOL = re.compile(r"complete: backbone (\d+), need (-?\d+), pool (\d+)")
COMPLETE_WIN = re.compile(r"-> CODE COMPLETED by (\w+)")
PROFILE = re.compile(r"profile: \d+ words in [\d.]+s, by #conflicts:(.*)")


def parse(text):
    r = {
        "result": "fail",
        "component": "",
        "best": "",
        "best_ever": "",
        "moves": "",
        "dcore_rounds": 0,
        "dcore_dead": 0,
        "dcore_completed": 0,
        "dcore": [],
        "lns_iters": "",
        "lns_skipped": "",
        "lns_budget_hit": "",
        "profile": "",
        "complete": "",
        "cuda_error": int("CUDA " in text and " at " in text),
        "timeout": int("TIMEOUT" in text),
        "too_large": int("too large for the shared-memory" in text),
        "elite_written": int("elite: legal code" in text),
    }
    for ln in text.splitlines():
        ln = ln.strip()
        m = DCORE_HOST.search(ln)
        if m:
            kind = {"exact": "exact", "mwis heuristic": "mwis"}.get(m[9], "budget")
            r["dcore"].append(f"{m[5]}/{m[6]}/{m[7]}/{m[8]}/{kind}")
            r["dcore_rounds"] += 1
            if "CODE COMPLETED" in m[10]:
                r["dcore_completed"] = 1
                r["component"] = "dcore-mwis" if kind == "mwis" else "dcore-host"
            if "backbone dead" in m[10]:
                r["dcore_dead"] += 1
            continue
        m = DCORE_GPU.search(ln)
        if m:
            r["dcore"].append(f"{m[1]}/{m[2]}/{m[3]}/-/gpu")
            r["dcore_rounds"] += 1
            r["dcore_completed"] = 1
            r["component"] = "dcore-gpu"
            continue
        m = DCORE_BIG.search(ln)
        if m:
            r["dcore"].append(f"{m[1]}/-/{m[2]}/-/too-large")
            r["dcore_rounds"] += 1
            continue
        if DCORE_BB.search(ln):
            r["dcore_completed"] = 1
            r["component"] = "dcore-backbone"
            continue
        m = LNS_WIN.search(ln)
        if m:
            r["component"] = f"lns-{m[1]}-for-{m[2]}"
            r["lns_iters"] = m[3]
            continue
        m = LNS_END.search(ln)
        if m:
            r["lns_iters"], r["lns_skipped"], r["lns_budget_hit"] = m[1], m[2], m[3]
            continue
        m = COMPLETE_POOL.search(ln)
        if m:
            r["complete"] = f"{m[1]}/{m[2]}/{m[3]}"
            continue
        m = COMPLETE_WIN.search(ln)
        if m:
            r["component"] = f"xline-{m[1]}"
            continue
        m = PROFILE.search(ln)
        if m:
            r["profile"] = m[1].strip()
            continue
        m = RESULT.search(ln)
        if m:
            r["result"] = "WIN" if m[1] == "1" else "fail"
            r["best"], r["best_ever"], r["moves"] = m[2], m[3] or "", m[4] or ""
            if m[1] == "1" and not r["component"]:
                r["component"] = "dcore" if "difference core" in (m[6] or "") else "walk"
    r["dcore"] = " ".join(r["dcore"][-8:])
    return r


FIELDS = [
    "result",
    "component",
    "best",
    "best_ever",
    "moves",
    "dcore_rounds",
    "dcore_dead",
    "dcore_completed",
    "dcore",
    "lns_iters",
    "lns_skipped",
    "lns_budget_hit",
    "profile",
    "complete",
    "cuda_error",
    "timeout",
    "too_large",
    "elite_written",
]


def main():
    meta_keys = None
    for path in sys.argv[1:]:
        text = open(path).read()
        first, _, body = text.partition("\n")
        meta = json.loads(first[6:]) if first.startswith("#META ") else {}
        if meta_keys is None:
            meta_keys = list(meta)
            print("\t".join(["file", *meta_keys, *FIELDS]))
        r = parse(body)
        print("\t".join([path, *(str(meta.get(k, "")) for k in meta_keys), *(str(r[k]) for k in FIELDS)]))


if __name__ == "__main__":
    main()
