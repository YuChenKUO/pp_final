"""Count, for the pairs6 primary trials of tabu+D-core and PT+D-core, how many walk-found solutions came
before the first D-core round, after a round, and after a reseed (rebuttal Q1)."""

import csv
import re
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcore_rounds import trial_dir

rows = [
    r
    for r in csv.DictReader(open(Path(__file__).resolve().parent / "pairs-trials.csv"))
    if r["run"] == "pairs6" and r["group"] == "primary107"
]
for m in ["dcore_b1m", "pt_dcore_b1m"]:
    tot = walk = early = withround = reseeded = missing = 0
    ts = []
    rounds_all = []
    reseeds_all = []
    for r in rows:
        if r["method"] != m:
            continue
        p = trial_dir(r["slot"], r["case"], r["seed"], m) / "stdout.log"
        try:
            txt = open(p).read()
        except OSError:
            missing += 1
            continue
        nr = len(re.findall(r"dcore [0-9.]+s \(started|dcore [0-9.]+s: theta", txt))
        rs = txt.count("reseed walks")
        rounds_all.append(nr)
        reseeds_all.append(rs)
        if r["status"] != "SUCCESS":
            continue
        tot += 1
        if "completed by difference core" in txt:
            continue
        walk += 1
        t = float(r["success_seconds"])
        ts.append(t)
        if nr == 0:
            early += 1
        else:
            withround += 1
            if rs > 0:
                reseeded += 1
    print(
        m,
        "solved",
        tot,
        "walk-solved",
        walk,
        "no round before solve",
        early,
        "with rounds",
        withround,
        "of which reseeded",
        reseeded,
        "median t",
        st.median(ts),
        "missing",
        missing,
    )
    print(
        "  all trials: median rounds",
        st.median(rounds_all),
        "median reseeds",
        st.median(reseeds_all),
        "trials with >=1 reseed",
        sum(x > 0 for x in reseeds_all),
        "/",
        len(reseeds_all),
    )
