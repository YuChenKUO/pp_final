#!/usr/bin/env python3
"""Merge benchmark runs from different jobs or machines into one time-to-solution comparison.

Usage:
  python3 benchmarks/echols/merge.py --out DIR [--plan PROVENANCE_JSON] RUN [RUN ...]

Each RUN is a benchmark.py --out directory. Inside one run the methods were interleaved on one
machine, an A/B comparison. Across runs they were not: rows from different runs differ in machine
or time window, so the merged table is a system-level comparison and says so.

A configuration is (method, N = --cpu-workers, walks, host). Virtual portfolios are derived
inside each run from its pt and dcore trials, as in REPORT.md. A configuration may span runs with
disjoint (case, seed) pairs with compatible solver binaries and hardware. A global dry-run plan
also detects missing jobs and includes their pending trials in the denominators.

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

from benchmark import (
    PORTFOLIOS,
    VALID_RESULTS,
    device,
    format_tts,
    pairing,
    status_of,
    virtual_plan,
    virtual_portfolios,
)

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


def trial_key(record):
    return record["case"], record.get("seed"), record["method"]


def case_identity(case):
    return tuple(case[field] for field in ("sha256", "target", "n", "d", "w"))


def planned_record(job, arguments):
    method = job["method"]
    walks = None
    if method != "echols":
        walks = arguments.get("walks")
        if method.startswith("cpu_"):
            walks = arguments.get("cpu_walks") or walks
    return dict(job, status="PENDING", success_seconds=None, walks=walks)


def binary_hash(provenance, option):
    executable = provenance["arguments"].get(option)
    if not executable:
        return None
    hashes = provenance.get("hashes", {})
    if executable in hashes:
        return hashes[executable]
    # Repository paths are stored relative to the source checkout, which may be on another host.
    relative = (key for key in hashes if not key.startswith("/") and executable.endswith("/" + key))
    return hashes.get(max(relative, key=len, default=None))


def compatibility(provenance, method):
    solver = PORTFOLIOS[method][0] if method in PORTFOLIOS else method
    backend = device(solver)
    option = "echols_bin" if solver == "echols" else "ours_cpu_bin" if backend == "cpu" else "ours_bin"
    fields = {
        "hostname": provenance.get("hostname"),
        "CPU model": provenance.get("cpu_model"),
        "solver SHA-256": binary_hash(provenance, option),
    }
    if backend == "gpu":
        gpu = [value.strip() for value in (provenance.get("gpu_info") or "").split(",")]
        model, driver = (gpu[0], gpu[2]) if len(gpu) == 3 else (None, None)
        fields.update({"GPU model": model, "GPU driver": driver})
    return fields


def trial_row(record, config, run):
    case, seed, method = trial_key(record)
    status = record["status"]
    tts = None
    if status in VALID_RESULTS:
        tts = record["success_seconds"] if status == "SUCCESS" else float("inf")
    return dict(
        config=config,
        case=case,
        seed=seed,
        method=method,
        status=status,
        tts_seconds=tts,
        monitor=status_of(record),
        work_result=record.get("work_result"),
        run=str(run) if run is not None else "",
    )


def checkpoint_protocol(arguments):
    if arguments.get("checkpoint_iters") is None:
        return None
    return arguments["checkpoint_iters"], arguments.get("dcore_iters"), arguments.get("pool_iters")


def merge(runs, plan_path=None):
    """(trials, problems, sources, budget); raises ValueError when the runs cannot be compared."""
    budgets, cases, trial_sources = set(), {}, {}
    protocols = set()
    trials, problems, sources = [], [], []
    config_sources, expected, delivered = {}, {}, {}
    if plan_path is not None:
        global_plan = json.loads(plan_path.read_text())
        plan_args = global_plan["arguments"]
        if plan_args.get("iters") is not None:
            raise ValueError(
                "merge.py handles time-budget statistics; fixed-work timings are in results.jsonl"
            )
        protocol = checkpoint_protocol(plan_args)
        protocols.add(protocol)
        budgets.add(plan_args["seconds"])
        cases.update((case["id"], case_identity(case)) for case in global_plan["cases"])
        plan = global_plan["plan"]
        if not plan or len({trial_key(job) for job in plan}) != len(plan):
            raise ValueError("global plan must contain a non-empty list of unique trials")
        for job in plan if protocol else plan + virtual_plan(plan):
            if job["case"] not in cases:
                raise ValueError(f"global plan references unknown case {job['case']!r}")
            expected[trial_key(job)] = planned_record(job, plan_args)
    for run in runs:
        provenance, records = load(run)
        arguments = provenance["arguments"]
        if arguments.get("iters") is not None:
            raise ValueError(
                "merge.py handles time-budget statistics; fixed-work timings are in results.jsonl"
            )
        protocol = checkpoint_protocol(arguments)
        protocols.add(protocol)
        if len(protocols) != 1:
            raise ValueError("runs use different checkpoint protocols")
        if protocol:
            records = [dict(record, status=record.get("time_result", record["status"])) for record in records]
        budgets.add(arguments["seconds"])
        run_cases = {case["id"]: case_identity(case) for case in provenance["cases"]}
        for case_id, identity in run_cases.items():
            if plan_path is not None and case_id not in cases:
                raise ValueError(f"case {case_id} in {run} is outside the global plan")
            if cases.setdefault(case_id, identity) != identity:
                raise ValueError(f"case {case_id} has a different input or target in {run}")
        unpaired, pending = pairing(records, provenance.get("plan"))
        bad = sorted({r["status"] for r in records if r["status"] not in VALID_RESULTS})
        if unpaired or pending or bad or any(r.get("stuck_pids") for r in records):
            problems.append(
                f"source {run} is incomplete ({len(pending)} pending, {len(unpaired)} unpaired "
                f"target(s), non-valid statuses {bad or 'none'})"
            )
        finished = {trial_key(r) for r in records}
        records = records + [
            planned_record(job, arguments)
            for job in provenance.get("plan", [])
            if trial_key(job) not in finished
        ]
        if not protocol:
            records = records + virtual_portfolios(records)  # derived from pt and dcore of this run
            finished = {trial_key(r) for r in records}
            records += [
                planned_record(job, arguments)
                for job in virtual_plan(provenance.get("plan", []))
                if trial_key(job) not in finished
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
        checked_configs = set()
        for r in records:
            config = config_of(r, provenance)
            case, seed, method = trial_key(r)
            key = (config, case, seed)
            if key in trial_sources:
                raise ValueError(
                    f"duplicate trial for {config!r}, case {case!r}, seed {seed}: "
                    f"{trial_sources[key]} and {run}"
                )
            trial_sources[key] = run
            if r["status"] not in {"PENDING", "UNAVAILABLE"} and config not in checked_configs:
                fields = compatibility(provenance, method)
                first_run, first_fields = config_sources.setdefault(config, (run, fields))
                if first_run != run:
                    for field, value in fields.items():
                        earlier = first_fields[field]
                        if not earlier or not value or value != earlier:
                            raise ValueError(
                                f"incompatible {field} for {config!r}: "
                                f"{first_run} ({earlier!r}) and {run} ({value!r})"
                            )
                checked_configs.add(config)
            if plan_path is not None:
                planned_key = trial_key(r)
                if planned_key not in expected or case not in run_cases:
                    raise ValueError(f"trial {planned_key!r} in {run} is outside the global plan")
                planned = expected[planned_key]
                if (
                    arguments["cpu_workers"] != plan_args["cpu_workers"]
                    or r.get("walks") != planned["walks"]
                    or r.get("seconds", arguments["seconds"]) != plan_args["seconds"]
                ):
                    raise ValueError(
                        f"trial {planned_key!r} in {run} has settings that differ from the global plan"
                    )
                if r.get("input_sha256", run_cases[case][0]) != cases[case][0]:
                    raise ValueError(f"trial {planned_key!r} in {run} has a different input hash")
                if planned_key in delivered:
                    raise ValueError(
                        f"duplicate global trial {planned_key!r}: {delivered[planned_key]} and {run}"
                    )
                delivered[planned_key] = run
            trials.append(trial_row(r, config, run))
    if len(budgets) != 1:
        raise ValueError(f"runs use different budgets {sorted(budgets)}; time-to-solution is not comparable")
    if plan_path is not None:
        missing = [record for key, record in expected.items() if key not in delivered]
        for record in missing:
            trials.append(trial_row(record, config_of(record, global_plan), None))
        pending = sum(t["status"] == "PENDING" and t["method"] not in PORTFOLIOS for t in trials)
        if pending:
            problems.append(f"global plan has {pending} pending trial(s)")
        if any(t["status"] == "PENDING" and t["method"] in PORTFOLIOS for t in trials):
            problems.append("global plan has pending virtual portfolio entries")
    # Paired across configurations: every configuration valid on the same (case, seed) set.
    valid = {t["config"]: set() for t in trials}
    for t in trials:
        if t["tts_seconds"] is not None:
            valid[t["config"]].add((t["case"], t["seed"]))
    everything = set().union(*valid.values()) if valid else set()
    for config in sorted(valid):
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


def write(out, trials, problems, sources, budget, plan_path=None):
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
    if plan_path is not None:
        lines += [f"Frozen global plan: `{plan_path}`.", ""]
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
    p.add_argument("--plan", type=Path, help="provenance.json from the frozen global benchmark dry-run")
    p.add_argument("runs", type=Path, nargs="+", help="benchmark.py --out directories")
    a = p.parse_args()
    if a.out.exists():
        p.error(f"{a.out} exists; merge into a new directory")
    try:
        trials, problems, sources, budget = merge(a.runs, a.plan)
    except (OSError, KeyError, ValueError) as error:
        print(f"cannot merge: {error}", file=sys.stderr)
        return 2
    if not trials:
        print("cannot merge: no trials", file=sys.stderr)
        return 2
    write(a.out, trials, problems, sources, budget, a.plan)
    print(f"Merged {len(trials)} trials from {len(a.runs)} run(s): {a.out / 'MERGED.md'}")
    for problem in problems:
        print(f"INCOMPLETE: {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
