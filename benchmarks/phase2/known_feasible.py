#!/usr/bin/env python3
"""Run serial paired experiments on the known-feasible extension dataset."""

import argparse
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier_campaign import read_code, run_arm  # noqa: E402
from phase2.dataset import sha256  # noqa: E402

METHODS = ("pt", "tabu", "completion")
ARMS = {"pool": ("enabled", "disabled"), "policy": ("thompson", "rotation")}


def main(comparison="pool"):
    description = "Compare cross-batch completion on and off for known-feasible targets."
    if comparison == "policy":
        description = "Compare search policies over repeated extensions from known-feasible starts."
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--solver", required=True, type=Path)
    parser.add_argument("--gpu", required=True)
    parser.add_argument("--seconds", type=int, default=300, help="wall budget per instance and arm")
    parser.add_argument("--slice-seconds", type=int, default=15)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--cases", nargs="+", help="subset for preflight")
    args = parser.parse_args()
    if not 0 < args.slice_seconds <= args.seconds:
        parser.error("use positive budgets with slices no longer than the wall budget")
    manifest, out, solver = args.manifest.resolve(), args.out.resolve(), args.solver.resolve()
    cases = [
        case
        for case in json.loads(manifest.read_text())["cases"]
        if case["suite"] == "replay"
        and not case["exclusion"]
        and (args.cases is None or case["id"] in args.cases)
    ]
    ids = {case["id"] for case in cases}
    if not cases or len(ids) != len(cases) or (args.cases and ids != set(args.cases)):
        parser.error("select unique, known-feasible cases from the manifest")
    gpu_info = (
        subprocess.check_output(
            ["nvidia-smi", "-i", args.gpu, "--query-gpu=name,uuid,driver_version", "--format=csv,noheader"],
            text=True,
            timeout=5,
        )
        .strip()
        .split(", ")
    )
    gpu = gpu_info[1]
    policies = comparison == "policy"
    arm_names = ARMS[comparison]
    out.mkdir(parents=True)
    provenance = dict(
        manifest_sha256=sha256(manifest),
        solver_sha256=sha256(solver),
        hostname=os.uname().nodename,
        gpu=gpu_info,
        budget_per_arm_seconds=args.seconds,
        slice_seconds=args.slice_seconds,
        seed=args.seed,
        cases=[c["id"] for c in cases],
        methods=METHODS,
        comparison=comparison,
        stop_after_first_extension=not policies,
        arm_names=arm_names,
    )
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    outcomes = Counter()
    history = {arm: defaultdict(dict) for arm in arm_names}
    paired = []
    with (out / "results.jsonl").open("w") as results:
        for index, case in enumerate(cases):
            path = manifest.parent / case["input"]
            start = read_code(case, path, case["sha256"], "archive", case["initial"])
            # Alternate the order across instances and run one solver at a time on the same GPU.
            arms = {}
            order = arm_names if index % 2 == 0 else arm_names[::-1]
            for arm in order:
                directory = out / case["id"] / arm
                previous = deepcopy(history[arm]) if policies else None
                try:
                    result = run_arm(
                        arm if policies else "rotation",
                        gpu,
                        [(case, start)],
                        {},
                        directory,
                        solver,
                        args.seed,
                        args.seconds,
                        args.slice_seconds,
                        policies or arm == "enabled",
                        methods=METHODS,
                        stop_after_success=not policies,
                        group_stats=previous,
                        reserve_completion_slot=not policies,
                    )
                except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                    result = {"error": str(error)}
                else:
                    if policies:
                        history[arm] = previous
                arms[arm] = result
            if any("error" in result for result in arms.values()):
                outcome = "execution_error"
            else:
                wins = [arm for arm, result in arms.items() if result["improved_instances"]]
                outcome = "both" if len(wins) == 2 else wins[0] if wins else "neither"
                if policies:
                    paired.append(arms)
            outcomes[outcome] += 1
            row = dict(
                case=case["id"],
                initial=case["initial"],
                target=case["target"],
                arm_order=order,
                outcome=outcome,
                arms=arms,
            )
            results.write(json.dumps(row) + "\n")
            results.flush()
            print(f"{index + 1}/{len(cases)} {case['id']}: {outcome}", flush=True)
    summary = outcomes
    if policies:
        summary = dict(
            outcomes=outcomes,
            valid_pairs=len(paired),
            paired_gain_difference=sum(
                pair["thompson"]["total_gain"] - pair["rotation"]["total_gain"] for pair in paired
            ),
            arms={arm: summarize_policy(paired, arm, args.seconds) for arm in arm_names},
        )
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


def summarize_policy(pairs, arm, budget):
    results = [pair[arm] for pair in pairs]
    gains = [result["total_gain"] for result in results]
    firsts = [result["instances"][0]["first_win"] for result in results]
    success_times = [first["certificate_seconds"] for first in firsts if first]
    method_stats = {}
    for method in METHODS:
        by_method = [result["methods"][method] for result in results]
        method_stats[method] = {
            metric: sum(row[metric] for row in by_method)
            for metric in ("selections", "elapsed_seconds", "wins")
        }
        method_stats[method]["first_to_final"] = sum(
            result["total_gain"] > 0 and result["instances"][0]["final_method"] == method
            for result in results
        )
    gpu_hours = len(results) * budget / 3600
    return dict(
        total_gain=sum(gains),
        gain_per_gpu_hour=sum(gains) / gpu_hours if gpu_hours else None,
        gain_distribution=Counter(gains),
        instances_with_method_switch=sum(result["switches_after_failure"] > 0 for result in results),
        solved=len(success_times),
        median_success_tts_seconds=median(success_times) if success_times else None,
        methods=method_stats,
        par2_seconds=(
            sum(first["certificate_seconds"] if first else 2 * budget for first in firsts) / len(results)
            if results
            else None
        ),
    )


if __name__ == "__main__":
    main()
