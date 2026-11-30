#!/usr/bin/env python3
"""Exercise the two Phase 2 controls on a prepared, small dataset."""

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from phase2.dataset import check, parameters, read_positions, sha256, write_positions  # noqa: E402
from solver_trial import run_trial  # noqa: E402


def distinct_sources(case, sources):
    return {
        frozenset(read_positions(source["certificate"], *parameters(case)))
        for source in sources
        if source["success"]
    }


def complete(case, backbone, directory, attempt):
    directory.mkdir()
    start = directory / "backbone.positions"
    write_positions(start, backbone, *parameters(case))
    outcome = attempt("completion", 1, start, case["target"], directory / "attempt")
    return {**outcome, "backbone_size": len(backbone)}


def pilot_case(case, manifest, directory, solver, env, seconds, source_seconds, source_drop):
    directory.mkdir()
    source_path = manifest.parent / case["input"]
    if sha256(source_path) != case["sha256"]:
        raise ValueError(f"{case['id']}: input hash mismatch")
    words = read_positions(source_path, *parameters(case))
    check(words, *parameters(case), case["initial"])
    smaller = directory / "source-start.positions"
    write_positions(smaller, sorted(words)[:-source_drop], *parameters(case))

    def attempt(method, seed, start, target, out):
        budget = source_seconds if target == case["initial"] else seconds
        return run_trial(case, method, seed, start, target, budget, out, solver, env)

    # Generate both pairs entirely below L+1 before invoking either completion arm.
    recipes = {"mixed": (("pt", 1), ("tabu", 2)), "single": (("pt", 3), ("pt", 4))}
    if case["suite"] == "frontier":
        recipes = {"initial_pool": recipes["mixed"]}
    generated, pools = {}, {}
    for label, recipe in recipes.items():
        generated[label] = [
            attempt(method, seed, smaller, case["initial"], directory / f"source-{label}-{seed}")
            for method, seed in recipe
        ]
        pools[label] = distinct_sources(case, generated[label])
    record = {
        "case": case["id"],
        "suite": case["suite"],
        "initial": case["initial"],
        "target": case["target"],
        "generation": generated,
        "distinct_sources": {label: len(pool) for label, pool in pools.items()},
    }
    if any(len(pool) < 2 for pool in pools.values()):
        return {**record, "skip": "insufficient_distinct_sources"}
    backbones = {}
    for label, (first, second) in pools.items():
        backbones[label] = sorted(first & second)
    if any(not backbone for backbone in backbones.values()):
        return {**record, "skip": "empty_backbone"}
    if case["suite"] == "replay":
        completions = {
            label: complete(case, backbone, directory / label, attempt)
            for label, backbone in backbones.items()
        }
        return {**record, "arms": completions}

    # Smoke-test one scheduled slot from the same prepared initial pool in both arms.
    on = complete(case, backbones["initial_pool"], directory / "enabled", attempt)
    off = attempt("pt", 1, source_path, case["target"], directory / "disabled")
    return {**record, "arms": {"enabled": on, "disabled": off}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--solver", required=True, type=Path)
    parser.add_argument("--gpu", required=True)
    parser.add_argument("--seconds", type=int, default=5, help="equal per-attempt budget in both arms")
    parser.add_argument("--source-seconds", type=int, help="source-generation budget per attempt")
    parser.add_argument("--suite", choices=("replay", "frontier"), help="run only the selected suite")
    parser.add_argument("--source-drop", type=int, default=2, help="words removed before generating sources")
    args = parser.parse_args()
    manifest, solver, out = args.manifest.resolve(), args.solver.resolve(), args.out.resolve()
    cases = [
        case
        for case in json.loads(manifest.read_text())["cases"]
        if args.suite is None or case["suite"] == args.suite
    ]
    source_seconds = args.seconds if args.source_seconds is None else args.source_seconds
    if not cases or min(args.seconds, source_seconds, args.source_drop) < 1:
        parser.error("select at least one case and use positive budgets and source drop")
    if any(args.source_drop >= case["initial"] for case in cases if not case["exclusion"]):
        parser.error("--source-drop must leave at least one word in each starting code")
    out.mkdir(parents=True)
    (out / "provenance.json").write_text(
        json.dumps(
            {
                "manifest_sha256": sha256(manifest),
                "solver_sha256": sha256(solver),
                "gpu": args.gpu,
                "hostname": os.uname().nodename,
                "seconds_per_attempt": args.seconds,
                "source_drop": args.source_drop,
                "source_seconds_per_attempt": source_seconds,
                "suite": args.suite,
                "planned_cases": len(cases),
                "gpu_info": subprocess.check_output(
                    [
                        "nvidia-smi",
                        "-i",
                        args.gpu,
                        "--query-gpu=name,uuid,driver_version",
                        "--format=csv,noheader",
                    ],
                    text=True,
                ).strip(),
            },
            indent=2,
        )
        + "\n"
    )
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=args.gpu)
    skips, outcomes = Counter(), Counter()
    paired = 0
    with (out / "results.jsonl").open("w") as results:
        for case in cases:
            record = (
                {"case": case["id"], "skip": case["exclusion"]}
                if case["exclusion"]
                else pilot_case(
                    case,
                    manifest,
                    out / case["id"],
                    solver,
                    env,
                    args.seconds,
                    source_seconds,
                    args.source_drop,
                )
            )
            results.write(json.dumps(record) + "\n")
            results.flush()
            arms = {label: arm["success"] for label, arm in record.get("arms", {}).items()}
            if record.get("skip"):
                skips[record["skip"]] += 1
            else:
                paired += 1
                outcomes.update(label for label, success in arms.items() if success)
            print(case["id"], record.get("skip") or arms, flush=True)
    summary = {"cases": len(cases), "paired": paired, "successes": outcomes, "skipped": skips}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
