#!/usr/bin/env python3
"""Rerun of the B2/B3 D-core ablations on one RTX 4090 (meow1 GPU 3), for the rebuttal (TQNf).

  python3 docs/results/ablation_ded_analysis.py <dir with results/ded-* and ded_gpumon.log>

Same targets, seeds, 300 s budget, binaries and pairing as docs/results/ablation_analysis.py.
ded_gpumon.log lists every compute process on the GPU once a minute; a pair counts as "shared"
when another user's process was logged between its start and end (end = stdout.log mtime).
B2 tabu cases 63 and 64 were moved to Murphy GPUs 2 and 3 (also RTX 4090) as results/ded-b2_tabu-<case>,
monitored by murphy_gpumon.log.
"""

import collections
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ablation_analysis import HU, flip_p  # noqa: E402

GROUPS = {
    "b2_pt": ("B2 consensus vs size-matched single walk, PT", "pt_dcore_b1m", "pt_dcore_b1m_single_matched"),
    "m6pt_ro": ("B3 completion vs reseed-only, PT", "pt_dcore_b1m", "pt_dcore_b1m_reseed_only"),
    "m6tabu_ro": ("B3 completion vs reseed-only, tabu", "dcore_b1m", "dcore_b1m_reseed_only"),
    "b2_tabu": ("B2 consensus vs size-matched single walk, tabu", "dcore_b1m", "dcore_b1m_single_matched"),
}
ME = {"b12902056", "ernestii26"}


def foreign_minutes(log):
    out = set()
    for line in open(log):
        f = line.split()
        if len(f) >= 3 and f[1] != "util" and f[2] not in ME:
            out.add(f[0][:16])
    return out


def shared(rows, root, busy):
    start = end = None
    for r in rows:
        log = root / Path(r["attempts"][0]["log"]).relative_to(Path(r["attempts"][0]["log"]).parents[6])
        e = log.stat().st_mtime
        s = e - r["elapsed_seconds"]
        start, end = min(start or s, s), max(end or e, e)
    t = dt.datetime.fromtimestamp(start).replace(second=0, microsecond=0)
    while t.timestamp() <= end + 60:
        if t.strftime("%Y-%m-%dT%H:%M") in busy:
            return True
        t += dt.timedelta(minutes=1)
    return False


def main(root):
    root = Path(root)
    busy_meow = foreign_minutes(root / "ded_gpumon.log")
    murphy = root / "murphy_gpumon.log"
    busy_murphy = foreign_minutes(murphy) if murphy.exists() else set()
    print("| group | pairs used | pairs | full | variant | + | - | p |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for grp, (label, full, var) in GROUPS.items():
        files = sorted(root.glob(f"results/ded-{grp}/results.jsonl")) + sorted(
            root.glob(f"results/ded-{grp}-*/results.jsonl")
        )
        if not files:
            print(f"| {label} | — | 0 | | | | | pending |")
            continue
        by = collections.defaultdict(dict)
        busy_of = {}
        for f in files:
            for line in open(f):
                r = json.loads(line)
                by[(r["case"], r["seed"])][r["method"]] = r
                busy_of[(r["case"], r["seed"])] = busy_meow if f.parent.name == f"ded-{grp}" else busy_murphy
        pairs = {
            k: a
            for k, a in by.items()
            if len(a) == 2 and all(x["status"] in ("SUCCESS", "TIMEOUT") for x in a.values())
        }
        flag = {k: shared(list(a.values()), root, busy_of[k]) for k, a in pairs.items()}
        for sel_name, keep in (
            ("all 19", lambda k: True),
            ("primary 15", lambda k: k[0] not in HU),
            ("all 19, GPU not shared", lambda k, flag=flag: not flag[k]),
        ):
            n = {full: 0, var: 0}
            d = collections.defaultdict(int)
            ks = [k for k in pairs if keep(k)]
            for k in ks:
                for m, x in pairs[k].items():
                    ok = x["status"] == "SUCCESS"
                    n[m] += ok
                    d[k[0]] += ok if m == var else -ok
            diffs = list(d.values())
            print(
                f"| {label} | {sel_name} | {len(ks)} | {n[full]} | {n[var]} | {sum(x > 0 for x in diffs)} | "
                f"{sum(x < 0 for x in diffs)} | {flip_p(diffs):.3g} |"
            )


if __name__ == "__main__":
    main(sys.argv[1])
