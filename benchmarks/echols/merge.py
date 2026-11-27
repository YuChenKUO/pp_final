#!/usr/bin/env python3
"""Merge benchmark runs from different jobs or machines into one time-to-solution comparison.

Usage:
  python3 benchmarks/echols/merge.py --out DIR RUN [RUN ...]

Each RUN is a benchmark.py --out directory. Inside one run the methods were interleaved on one
machine, an A/B comparison. Across runs they were not: rows from different runs differ in machine
or time window, so the merged table is a system-level comparison and says so.

A configuration is (method, N = --cpu-workers, walks, host). Virtual portfolios are derived
inside each run from its pt and dcore trials, as in REPORT.md. The merge refuses runs that give the
same case different inputs or targets, use different budgets, or repeat a configuration. It marks
the result INCOMPLETE when a configuration lacks a valid result for a (case, seed) that another
has, or when a source run was itself incomplete.

Writes DIR/trials.csv (one row per trial; tts_seconds is inf when unsolved, so the success-over-
time curve can be plotted from it), DIR/summary.csv and DIR/MERGED.md. DIR must not exist.
"""

import argparse
import collections
import csv
import json
import statistics
import sys
from pathlib import Path

from benchmark import VALID_RESULTS, format_tts, pairing, status_of, virtual_plan, virtual_portfolios

FRACTIONS = (0.1, 0.25, 0.5, 1.0)  # success-curve checkpoints, as fractions of the budget


def load(run):
    provenance = json.loads((run / "provenance.json").read_text())
    lines = (run / "results.jsonl").read_text().splitlines()
    return provenance, [json.loads(line) for line in lines if line.strip()]


def config_of(record, provenance):
    label = f"{record['method']} N={provenance['arguments']['cpu_workers']}"
    if record.get("walks"):
        label += f" walks={record['walks']}"
    return f"{label} @{provenance.get('hostname', '?').split('.')[0]}"


def merge(runs):
    """(trials, problems, sources, budget); raises ValueError when the runs cannot be compared."""
    budgets, cases, owner = set(), {}, {}
    trials, problems, sources = [], [], []
    for run in runs:
        provenance, records = load(run)
        budgets.add(provenance["arguments"]["seconds"])
        for case in provenance["cases"]:
            key = (case["sha256"], case["target"], case["n"], case["d"], case["w"])
            if cases.setdefault(case["id"], key) != key:
                raise ValueError(f"case {case['id']} has a different input or target in {run}")
        unpaired, pending = pairing(records, provenance.get("plan"))
        bad = sorted({r["status"] for r in records if r["status"] not in VALID_RESULTS})
        if unpaired or pending or bad or any(r.get("stuck_pids") for r in records):
            problems.append(
                f"source {run} is incomplete ({len(pending)} pending, {len(unpaired)} unpaired "
                f"target(s), non-valid statuses {bad or 'none'})"
            )
        finished = {(r["case"], r.get("seed"), r["method"]) for r in records}
        pending_records = [
            dict(
                job,
                status="PENDING",
                success_seconds=None,
                walks=(
                    None
                    if job["method"] == "echols"
                    else (
                        provenance.get("arguments", {}).get("cpu_walks")
                        if job["method"].startswith("cpu_")
                        else None
                    )
                    or provenance.get("arguments", {}).get("walks")
                ),
            )
            for job in provenance.get("plan", [])
            if (job["case"], job.get("seed"), job["method"]) not in finished
        ]
        records = records + pending_records
        records = records + virtual_portfolios(records)  # derived from pt and dcore of this run
        finished = {(r["case"], r.get("seed"), r["method"]) for r in records}
        records += [
            dict(
                job,
                status="PENDING",
                success_seconds=None,
                walks=provenance.get("arguments", {}).get("walks"),
            )
            for job in virtual_plan(provenance.get("plan", []))
            if (job["case"], job["seed"], job["method"]) not in finished
        ]
        hashes = provenance.get("hashes", {})
        sources.append(
            dict(
                run=str(run),
                host=provenance.get("hostname"),
                cpu=provenance.get("cpu_model"),
                gpu=(provenance.get("gpu_info") or "—").split(",")[0],
                commit=(provenance.get("repo_commit") or "?")[:7]
                + ("+dirty" if provenance.get("repo_changes") else ""),
                cwsa_source=(hashes.get("src/cwsa.cu") or "—")[:12],
            )
        )
        for r in records:
            config = config_of(r, provenance)
            if owner.setdefault(config, run) != run:
                raise ValueError(f"configuration {config!r} appears in both {owner[config]} and {run}")
            valid = r["status"] in VALID_RESULTS
            tts = None
            if valid:
                tts = r["success_seconds"] if r["status"] == "SUCCESS" else float("inf")
            trials.append(
                dict(
                    config=config,
                    case=r["case"],
                    seed=r.get("seed"),
                    method=r["method"],
                    status=r["status"],
                    tts_seconds=tts,
                    monitor=status_of(r),
                    run=str(run),
                )
            )
    if len(budgets) != 1:
        raise ValueError(f"runs use different budgets {sorted(budgets)}; time-to-solution is not comparable")
    # Paired across configurations: every configuration valid on the same (case, seed) set.
    valid = collections.defaultdict(set)
    for t in trials:
        if t["tts_seconds"] is not None:
            valid[t["config"]].add((t["case"], t["seed"]))
    everything = set().union(*valid.values()) if valid else set()
    for config in sorted(owner):
        missing = sorted(everything - valid[config])
        if missing:
            shown = ", ".join(f"{c} seed {s}" for c, s in missing[:5]) + (" …" if len(missing) > 5 else "")
            problems.append(f"{config} has no valid result for {len(missing)} (case, seed): {shown}")
    return trials, problems, sources, budgets.pop()


def summarise(trials):
    groups = collections.defaultdict(list)
    for t in trials:
        groups[(t["case"], t["config"])].append(t)
    rows = []
    for (case, config), group in sorted(groups.items()):
        solved = [t for t in group if t["status"] == "SUCCESS"]
        rows.append(
            dict(
                case=case,
                config=config,
                planned_runs=len(group),
                valid_runs=sum(t["tts_seconds"] is not None for t in group),
                incomplete_runs=sum(t["tts_seconds"] is None for t in group),
                successes=len(solved),
                success_rate=len(solved) / len(group),
                median_tts_seconds=(
                    statistics.median(t["tts_seconds"] for t in group)
                    if all(t["tts_seconds"] is not None for t in group)
                    else None
                ),
                not_clean=sum(t["monitor"] != "clean" for t in group),
            )
        )
    return rows


def write(out, trials, problems, sources, budget):
    out.mkdir(parents=True)
    with (out / "trials.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(trials[0]))
        writer.writeheader()
        writer.writerows(trials)
    rows = summarise(trials)
    with (out / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["case"])
        writer.writeheader()
        writer.writerows(rows)
    lines = ["# Merged benchmark comparison", ""]
    if problems:
        lines += ["**INCOMPLETE COMPARISON — do not rank configurations from this table.**", ""]
        lines += [f"- {p}." for p in problems] + [""]
    lines += [
        f"Budget {budget:g} s per trial. Methods were interleaved A/B only inside each source run;",
        "rows from different runs were measured on different machines or in different time windows,",
        "so comparisons across runs are system-level, not equal-hardware. CPU core(s) versus GPU +",
        "host core(s) is never an equal-hardware speedup. No statistical significance claim.",
        "Median TTS counts unsolved trials as infinite. not clean = interference or unknown trials,",
        "still counted; see each source REPORT.md. Success denominators include all planned trials.",
        "TTS is withheld for groups with infrastructure failures, invalid results or pending trials.",
        "",
        "## Sources",
        "",
        "| run | host | CPU | GPU | commit | cwsa.cu sha256 |",
        "|---|---|---|---|---|---|",
        *(
            f"| {s['run']} | {s['host']} | {s['cpu']} | {s['gpu']} | {s['commit']} | {s['cwsa_source']} |"
            for s in sources
        ),
        "",
        "## Per target",
        "",
        "| target | configuration | solved / planned | median TTS (s) | not clean |",
        "|---|---|---:|---:|---:|",
        *(
            f"| {r['case']} | {r['config']} | {r['successes']}/{r['planned_runs']} | "
            f"{format_tts(r['median_tts_seconds'], budget)} | {r['not_clean']} |"
            for r in rows
        ),
        "",
        "## Share of planned trials solved within t (all targets pooled)",
        "",
        "Pooled over the targets each configuration ran; only comparable when the table is complete.",
        "",
        "| configuration | planned | " + " | ".join(f"t = {f * budget:g} s" for f in FRACTIONS) + " |",
        "|---|---:|" + "---:|" * len(FRACTIONS),
    ]
    by_config = collections.defaultdict(list)
    for t in trials:
        by_config[t["config"]].append(t["tts_seconds"] if t["tts_seconds"] is not None else float("inf"))
    for config, times in sorted(by_config.items()):
        shares = [sum(x <= f * budget for x in times) / len(times) for f in FRACTIONS]
        lines.append(f"| {config} | {len(times)} | " + " | ".join(f"{s:.0%}" for s in shares) + " |")
    (out / "MERGED.md").write_text("\n".join(lines) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, required=True, help="new directory for the merged tables")
    p.add_argument("runs", type=Path, nargs="+", help="benchmark.py --out directories")
    a = p.parse_args()
    if a.out.exists():
        p.error(f"{a.out} exists; merge into a new directory")
    try:
        trials, problems, sources, budget = merge(a.runs)
    except (OSError, KeyError, ValueError) as error:
        print(f"cannot merge: {error}", file=sys.stderr)
        return 2
    if not trials:
        print("cannot merge: no trials", file=sys.stderr)
        return 2
    write(a.out, trials, problems, sources, budget)
    print(f"Merged {len(trials)} trials from {len(a.runs)} run(s): {a.out / 'MERGED.md'}")
    for problem in problems:
        print(f"INCOMPLETE: {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
