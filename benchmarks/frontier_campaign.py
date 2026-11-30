#!/usr/bin/env python3
"""Run paired frontier campaigns with independent solutions and identical GPU allocations."""

import argparse
import json
import os
import random
import subprocess
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from phase2.dataset import check, parameters, read_positions, sha256, write_positions
from solver_trial import METHODS, run_trial

POLICIES = ("thompson", "rotation")


@dataclass(frozen=True)
class Code:
    path: Path
    words: frozenset
    method: str
    lineage: int | None = None


def read_code(case, path, predicted_hash, method, size):
    if sha256(path) != predicted_hash:
        raise ValueError(f"input hash mismatch: {path}")
    words = read_positions(path, *parameters(case))
    check(words, *parameters(case), size)
    return Code(path, frozenset(words), method)


@dataclass
class Entry:
    case: dict
    best: Code
    pool: dict
    lineage: int = 1
    elite: Code | None = None
    last_method: str = "pt"
    won: bool = False
    attempts: int = 0
    first_win: dict | None = None
    stats: dict = field(default_factory=lambda: defaultdict(Counter))

    def sources(self, size):
        return [code for code in self.pool.values() if size - max(2, size // 100) <= len(code.words) <= size]


def completion_sources(entry, peers, enabled):
    if enabled is False:
        return []
    size = len(entry.best.words)
    own = entry.sources(size)
    others = [code for peer in peers if peer is not entry for code in peer.sources(size)]
    if enabled:
        own_words = {code.words for code in own}
        if not any(code.lineage is not None and code.words not in own_words for code in others):
            return []
    return list({code.words: code for code in (*others, *own)}.values())


def choose(policy, entry, shared, rng, available):
    if entry.attempts == 0:
        return "pt"
    if entry.won and entry.last_method in available:
        return entry.last_method
    if policy == "rotation":
        order = list(METHODS)
        after = order.index(entry.last_method) + 1
        return next(method for method in order[after:] + order[:after] if method in available)

    def draw(method):
        local, group = entry.stats[method], shared[method]
        wins = local["wins"] + group["wins"]
        losses = local["misses"] + group["misses"]
        value = rng.betavariate(1 + wins, 1 + losses)
        if method == entry.last_method and not entry.won:
            value *= 0.5
        return value * (0.3 if method == "lns" else 1.0)

    return max(available, key=draw)


def attempt(
    entry,
    peers,
    policy,
    shared,
    rng,
    seed,
    directory,
    solver,
    env,
    deadline,
    slice_seconds,
    enabled,
    methods,
    reserve_completion_slot,
):
    case = entry.case
    sources = completion_sources(entry, peers, enabled)
    backbone = ()
    if len(sources) >= 2:
        backbone = sources[0].words.intersection(*(code.words for code in sources[1:]))
    available = [
        m
        for m in methods
        if m != "completion" or backbone or (enabled is not None and reserve_completion_slot)
    ]
    scheduled = choose(policy, entry, shared, rng, available)
    switched = bool(entry.attempts and not entry.won and scheduled != entry.last_method)
    method = "pt" if scheduled == "completion" and not backbone else scheduled
    entry.attempts += 1
    start = entry.best
    if method == "lns" and entry.elite and len(entry.elite.words) == len(start.words):
        start = entry.elite
        entry.elite = None
    path = directory / f"{case['id']}-l{entry.lineage}-{entry.attempts:05d}"
    if method == "completion":
        path.mkdir()
        backbone_path = path / "backbone.positions"
        write_positions(backbone_path, sorted(backbone), *parameters(case))
        start = Code(backbone_path, frozenset(backbone), "pool")
        path /= "solver"
    elite_path = path / "elite.positions"
    budget = min(slice_seconds, max(0, deadline - time.monotonic()))
    if budget <= 0:
        return None
    solver_seed = random.Random(f"{seed}:{case['id']}:{entry.lineage}:{entry.attempts}").randrange(1, 2**32)
    result = run_trial(
        case,
        method,
        solver_seed,
        start.path,
        len(entry.best.words) + 1,
        budget,
        path,
        solver,
        env,
        elite=elite_path,
        deadline=deadline,
    )
    result.update(
        case=case["id"],
        lineage=entry.lineage,
        scheduled_method=scheduled,
        switched_after_failure=switched,
        start_method=start.method,
        start_sha256=sha256(start.path),
        sources=[
            {"method": src.method, "size": len(src.words), "path": str(src.path), "lineage": src.lineage}
            for src in sources
        ]
        if method == "completion"
        else [],
        backbone_size=len(backbone) if method == "completion" else None,
    )
    entry.last_method, entry.won = scheduled, result["success"]
    if result["success"]:
        certificate = Path(result["certificate"])
        words = frozenset(read_positions(certificate, *parameters(case)))
        entry.best = Code(certificate, words, method, entry.lineage)
        entry.pool[method] = entry.best
        entry.elite = None
        if entry.first_win is None:
            keys = "method", "component", "target", "certificate", "certificate_sha256"
            entry.first_win = {**{key: result[key] for key in keys}, "recorded_at": time.time()}
    elif not result["deadline_reached"] and elite_path.exists():
        words = read_positions(elite_path, *parameters(case))
        check(words, *parameters(case), len(entry.best.words))
        entry.elite = Code(elite_path, frozenset(words), method, entry.lineage)
        entry.pool[method] = entry.elite
    if result["success"] or not result["deadline_reached"]:
        outcome = "wins" if entry.won else "misses"
        for stats in (entry.stats, shared):
            stats[method][outcome] += 1
    return result


def gpu_processes(gpu):
    output = subprocess.check_output(
        ["nvidia-smi", "-i", gpu, "--query-compute-apps=pid", "--format=csv,noheader"], text=True, timeout=5
    )
    return output.split()


def run_arm(
    policy,
    gpu,
    starts,
    initial_pools,
    directory,
    solver,
    seed,
    budget,
    slice_seconds,
    enabled,
    *,
    methods=tuple(METHODS),
    stop_after_success=False,
    group_stats=None,
    reserve_completion_slot=True,
):
    if stop_after_success and len(starts) != 1:
        raise ValueError("early success stop applies to one extension instance")
    directory.mkdir(parents=True)
    lineages = (1,) if enabled is None else (1, 2)
    entries = [
        Entry(
            case, start, {code.method: code for code in (*initial_pools.get(case["id"], ()), start)}, lineage
        )
        for case, start in starts
        for lineage in lineages
    ]
    by_case = defaultdict(list)
    instance_stats = defaultdict(lambda: defaultdict(Counter))
    for entry in entries:
        by_case[entry.case["id"]].append(entry)
        entry.stats = instance_stats[entry.case["id"]]
    if group_stats is None:
        group_stats = defaultdict(dict)
    rng = random.Random(f"{seed}:{starts[0][0]['id']}")
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=gpu)
    method_results = {
        method: dict(selections=0, elapsed_seconds=0.0, wins=0, components=Counter()) for method in methods
    }
    processes_before = gpu_processes(gpu)
    started_wall = time.time()
    started = time.monotonic()
    deadline = started + budget
    switches = 0
    with (directory / "attempts.jsonl").open("w") as log:
        while time.monotonic() < deadline:
            eligible = [entry for entry in entries if can_extend(entry)]
            if not eligible:
                break
            entry = min(eligible, key=lambda e: e.attempts)
            _, d, w = parameters(entry.case)
            class_stats = group_stats[d, w]
            for method in methods:
                class_stats.setdefault(method, Counter())
            row = attempt(
                entry,
                by_case[entry.case["id"]],
                policy,
                class_stats,
                rng,
                seed,
                directory,
                solver,
                env,
                deadline,
                slice_seconds,
                enabled,
                methods,
                reserve_completion_slot,
            )
            if row is None:
                break
            stats = method_results[row["method"]]
            stats["selections"] += 1
            stats["elapsed_seconds"] += row["elapsed_seconds"]
            switches += row["switched_after_failure"]
            if row["success"]:
                stats["wins"] += 1
                stats["components"][row["component"]] += 1
                row["certificate_seconds"] = max(0.0, Path(row["certificate"]).stat().st_mtime - started_wall)
                if entry.first_win["certificate"] == row["certificate"]:
                    entry.first_win["certificate_seconds"] = row["certificate_seconds"]
            log.write(json.dumps(row) + "\n")
            log.flush()
            if stop_after_success and row["success"]:
                break
    elapsed = time.monotonic() - started
    instances = [instance_result(group) for group in by_case.values()]
    gain = sum(row["gain"] for row in instances)
    summary = dict(
        policy=policy,
        completion_enabled=enabled,
        gpu=gpu,
        seed=seed,
        allocated_gpu_seconds=budget,
        elapsed_seconds=elapsed,
        improved_instances=sum(row["gain"] > 0 for row in instances),
        total_gain=gain,
        gain_per_gpu_hour=gain * 3600 / budget,
        methods=method_results,
        instances=instances,
        switches_after_failure=switches,
        gpu_processes_before=processes_before,
        gpu_processes_after=gpu_processes(gpu),
    )
    (directory / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def can_extend(entry):
    limit = min(
        bound
        for bound in (entry.case["upper_bound"], entry.case.get("max_code_size"), 65535)
        if bound is not None
    )
    return len(entry.best.words) < limit


def instance_result(group):
    best = max(group, key=lambda entry: (len(entry.best.words), -entry.best.path.stat().st_mtime_ns))
    wins = [entry.first_win for entry in group if entry.first_win]
    size = len(best.best.words)
    return dict(
        case=best.case["id"],
        initial=best.case["initial"],
        final=size,
        gain=size - best.case["initial"],
        first_win=min(wins, key=lambda win: win["recorded_at"], default=None),
        final_certificate=str(best.best.path),
        final_sha256=sha256(best.best.path),
        final_method=best.best.method,
    )


def load_pools(path, starts):
    cases = {case["id"]: case for case, _ in starts}
    pools = {}
    if path is None:
        return pools
    with path.open() as stream:
        for row in map(json.loads, stream):
            case = cases.get(row["case"])
            if case is None:
                continue
            pools[case["id"]] = [
                read_code(
                    case,
                    Path(source["certificate"]),
                    source["certificate_sha256"],
                    source["method"],
                    case["initial"],
                )
                for source in row.get("generation", {}).get("initial_pool", [])
                if source["success"]
            ]
    return pools


def main(comparison):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--solver", required=True, type=Path)
    parser.add_argument("--gpus", required=True, nargs=2)
    parser.add_argument("--seconds", required=True, type=int, help="wall budget per GPU in each repetition")
    parser.add_argument("--slice-seconds", type=int, default=5)
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--initial-pools", type=Path, help="optional Phase 2 frontier pilot JSONL")
    args = parser.parse_args()
    if min(args.seconds, args.slice_seconds, args.repetitions) < 1:
        parser.error("budgets and repetitions must be positive")
    manifest, solver, out = args.manifest.resolve(), args.solver.resolve(), args.out.resolve()
    cases = json.loads(manifest.read_text())["cases"]
    starts = [
        (c, read_code(c, manifest.parent / c["input"], c["sha256"], "archive", c["initial"]))
        for c in cases
        if c["suite"] == "frontier" and not c["exclusion"]
    ]
    if not starts:
        parser.error("manifest contains no eligible frontier entries")
    pools = load_pools(args.initial_pools, starts)
    gpus = [
        subprocess.check_output(
            ["nvidia-smi", "-i", gpu, "--query-gpu=name,uuid,driver_version", "--format=csv,noheader"],
            text=True,
            timeout=5,
        )
        .strip()
        .split(", ")
        for gpu in args.gpus
    ]
    if gpus[0][0] != gpus[1][0] or gpus[0][1] == gpus[1][1]:
        parser.error("pass two distinct GPUs of the same model")
    out.mkdir(parents=True)
    provenance = dict(
        manifest_sha256=sha256(manifest),
        solver_sha256=sha256(solver),
        hostname=os.uname().nodename,
        gpus=gpus,
        initial_pools_sha256=sha256(args.initial_pools) if args.initial_pools else None,
        cases=[case for case, _ in starts],
        slice_seconds=args.slice_seconds,
        seed=args.seed,
        repetitions=args.repetitions,
        allocated_gpu_seconds=args.seconds,
        comparison=comparison,
    )
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    summaries = []
    arms = (
        [(policy, policy, None) for policy in POLICIES]
        if comparison == "policy"
        else [("enabled", "rotation", True), ("disabled", "rotation", False)]
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        for repetition in range(args.repetitions):
            rep = out / f"rep{repetition + 1}"
            rep.mkdir()
            jobs = [
                pool.submit(
                    run_arm,
                    policy,
                    gpus[(i + repetition) % 2][1],
                    starts,
                    pools,
                    rep / label,
                    solver,
                    args.seed + repetition,
                    args.seconds,
                    args.slice_seconds,
                    enabled,
                )
                for i, (label, policy, enabled) in enumerate(arms)
            ]
            for (label, _, _), job in zip(arms, jobs):
                summary = job.result()
                summaries.append(dict(repetition=repetition + 1, arm=label, **summary))
                print(rep.name, label, "gain", summary["total_gain"], flush=True)
    (out / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")
