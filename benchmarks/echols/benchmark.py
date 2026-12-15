#!/usr/bin/env python3
"""Run paired benchmarks with a wall-clock or fixed-iteration budget."""

import argparse
import collections
import concurrent.futures
import csv
import datetime
import json
import os
import random
import re
import shutil
import signal
import statistics
import subprocess
import sys
import time
from pathlib import Path

from common import (
    RESULT_GRACE,
    ROOT,
    check,
    published_by,
    read_binary,
    read_positions,
    sha256,
    terminate,
    write_binary,
    write_positions,
)
from monitor import (
    MIN_SAMPLE_INTERVAL,
    TrialMonitor,
    assess,
    cpu_model,
    parse_cwsa_log,
    query,
    smt_siblings,
    spread_cpus,
    thread_siblings,
)

HERE = Path(__file__).resolve().parent
PHASE1_MANIFEST = ROOT / "data/datasets/old_codes/phase1_candidates.json"
PHASE1_ASSIGNMENTS = ROOT / "docs/phase1_gpu_assignments.csv"
PHASE1_GPU_METHODS = "gpu_tabu,dcore,pt,pt_dcore,lns"
# Our methods. device "gpu" runs --ours-bin on --gpu; device "cpu" runs --ours-cpu-bin (the CPU
# port, src/cwsa_cpu.cpp) on the --cpu-workers cores with -threads --cpu-workers and no GPU visible.
# The CPU port takes the same command line (plus -threads) and prints the same RESULT line as cwsa;
# add its methods here with the same arguments as the GPU method they mirror.
# best_ever: cwsa's bestEver is the lowest cost any walk reached (tabu and PT walks, including
# bests from before D-core reseeds) and is kept only where marked; LNS runs no walks.
# Ablations of pt_dcore: _noreseed never restarts walks from the backbone, _nopool skips the GPU
# pool heuristic (-dgpu 0) so only the exact clique search completes the code.
METHODS = {
    "gpu_tabu": dict(device="gpu", args=["-tabu"], best_ever=True),
    "pt": dict(device="gpu", args=["-pt", "0.3", "3.0"], best_ever=True),
    "dcore": dict(device="gpu", args=["-dcore", "10"], best_ever=True),
    "pt_dcore": dict(device="gpu", args=["-pt", "0.3", "3.0", "-dcore", "10"], best_ever=True),
    "pt_dcore_adaptive": dict(
        device="gpu", args=["-pt", "0.3", "3.0", "-dcore", "10", "-dcore-adaptive"], best_ever=True
    ),
    "pt_dcore_noreseed": dict(
        device="gpu", args=["-pt", "0.3", "3.0", "-dcore", "10", "-noreseed"], best_ever=True
    ),
    "pt_dcore_nopool": dict(
        device="gpu", args=["-pt", "0.3", "3.0", "-dcore", "10", "-dgpu", "0"], best_ever=True
    ),
    "lns": dict(device="gpu", args=["-lns", "6"]),
    # No-walk, no-consensus baseline (review W4): remove r random seed words and complete with
    # D-core's pipeline (GPU pool enumeration, GPU pool heuristic, host clique with a 10^6 budget);
    # r starts at 1, grows after each proven-dead round and shrinks after an oversized pool.
    "rand_repair_b1m": dict(device="gpu", args=["-rand-repair", "1", "-clique-budget", "1000000"]),
    # Timed D-core with a 10^6-node host clique budget (Phase 1 used 10^7, and no budget-exhausted
    # round ever completed a code; the largest completion took 385,058 nodes).
    "dcore_b1m": dict(device="gpu", args=["-dcore", "10", "-clique-budget", "1000000"], best_ever=True),
    # GPU-pool-heuristic ablation: dcore_b1m without the GPU pool heuristic (-dgpu 0). The heuristic runs
    # for up to 3 s per round while the walks wait; pools go straight to the quick check and host search.
    "dcore_b1m_dgpu0": dict(
        device="gpu", args=["-dcore", "10", "-clique-budget", "1000000", "-dgpu", "0"], best_ever=True
    ),
    "pt_dcore_b1m": dict(
        device="gpu", args=["-pt", "0.3", "3.0", "-dcore", "10", "-clique-budget", "1000000"], best_ever=True
    ),
    # Camera-ready B4: dcore_b1m that never restarts walks from the backbone, to test whether
    # reseeding hurts tabu.
    "dcore_b1m_noreseed": dict(
        device="gpu", args=["-dcore", "10", "-clique-budget", "1000000", "-noreseed"], best_ever=True
    ),
    # Reviewer ablations on the b1m setting: _reseed_only keeps the backbone reseeding but skips
    # pool enumeration and completion; _single builds the backbone from the lowest-cost walk only;
    # _single_matched also trims it to the consensus backbone's size each round (critique M7);
    # _b1e5 lowers the host clique budget once more (budget sweep 1e5 / 1e6 / 1e7 = pt_dcore).
    **{
        f"{prefix}dcore_{suffix}": dict(
            device="gpu",
            args=engine + ["-dcore", "10", "-clique-budget", budget] + extra,
            best_ever=True,
        )
        for prefix, engine in (("", []), ("pt_", ["-pt", "0.3", "3.0"]))
        for suffix, budget, extra in (
            ("b1m_reseed_only", "1000000", ["-dcore-reseed-only"]),
            ("b1m_single", "1000000", ["-dcore-single"]),
            ("b1m_single_matched", "1000000", ["-dcore-single-matched"]),
            ("b1e5", "100000", []),
        )
    },
    # Real two-stage portfolios (not the virtual ones below): run the first engine for half of
    # the time budget; if it ends without a code, start the second from the seed code for the rest
    # of the budget within the same trial. Timed mode only.
    "portfolio_tabu_pt": dict(
        device="gpu", args=["-tabu"], stages=[["-tabu"], ["-pt", "0.3", "3.0"]], best_ever=True
    ),
    "portfolio_tabu_pt_dcore_b1m": dict(
        device="gpu",
        args=["-tabu"],
        stages=[["-tabu"], ["-pt", "0.3", "3.0", "-dcore", "10", "-clique-budget", "1000000"]],
        best_ever=True,
    ),
    "cpu_pt_dcore": dict(device="cpu", args=["-pt", "0.3", "3.0", "-dcore", "10"]),
    # E1: blocking vs overlapped host search under fixed work (needs --iters). pt_dcore_b1m with
    # -deterministic blocks the walks during the host search; _overlap runs it beside them and applies
    # the result at a fixed later step, so both arms trigger rounds at the same steps.
    "pt_dcore_b1m_overlap": dict(
        device="gpu",
        args=["-pt", "0.3", "3.0", "-dcore", "10", "-clique-budget", "1000000", "-dcore-overlap"],
        best_ever=True,
    ),
    # The CPU port of gpu_tabu, for the same-host CPU vs GPU success comparison.
    "cpu_tabu": dict(device="cpu", args=["-tabu"]),
    # The CPU port of pt_dcore_b1m (same arguments), for the same-hardware comparison with Echols.
    "cpu_pt_dcore_b1m": dict(
        device="cpu", args=["-pt", "0.3", "3.0", "-dcore", "10", "-clique-budget", "1000000"]
    ),
    "cpu_pt_dcore_adaptive": dict(
        device="cpu", args=["-pt", "0.3", "3.0", "-dcore", "10", "-dcore-adaptive"]
    ),
}
VALID_RESULTS = {"SUCCESS", "TIMEOUT", "NOT_FOUND"}


def device(method):
    return "cpu" if method == "echols" else METHODS[method]["device"]


# --pairs runs two trials from threads; preexec_fn is unsafe with threads, so pin after spawning.
THREADED = False


def launch(command, directory, log, cpus, env):
    def affinity():
        os.sched_setaffinity(0, cpus)

    with open(log, "wb") as output:
        process = subprocess.Popen(
            command,
            cwd=directory,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            preexec_fn=None if THREADED else affinity,
            env=env,
        )
    if THREADED:
        os.sched_setaffinity(process.pid, cpus)
    return process


def certificate(path, case, binary):
    words = read_binary(path, case["n"]) if binary else read_positions(path, case["n"], case["d"], case["w"])
    check(words, case["n"], case["d"], case["w"])
    if len(words) < case["target"]:
        raise ValueError(f"certificate size {len(words)} < target {case['target']}")
    return words


def checkpoint_results(record, work, seconds):
    status = record["status"]
    if status not in VALID_RESULTS:
        return status, status
    completed = record.get("checkpoint_work_done")
    if status == "SUCCESS":
        work_result = "CENSORED" if completed is None else "SUCCESS" if completed <= work else "NOT_FOUND"
        return work_result, "SUCCESS" if record["success_seconds"] <= seconds else "NOT_FOUND"
    exhausted = record.get("checkpoint_exhausted")
    work_observed = exhausted or (completed is not None and completed >= work)
    time_observed = exhausted or record.get("checkpoint_search_seconds", 0) >= seconds
    return ("NOT_FOUND" if work_observed else "CENSORED", "NOT_FOUND" if time_observed else "CENSORED")


def run_trial(
    case,
    method,
    seed,
    directory,
    seconds,
    workers,
    cpus,
    walks,
    gpu,
    echols,
    ours,
    ours_cpu=None,
    cpu_walks=None,
    monitor_interval=0.0,
    max_foreign_cpu=0.10,
    sampler_cpus=None,
    reap_seconds=10.0,
    iters=None,
    dcore_iters=20000,
    pool_iters=5000,
    checkpoint_iters=None,
    wall_deadline=None,
):
    directory.mkdir(parents=True)
    n, d, w, target = (case[k] for k in ("n", "d", "w", "target"))
    on_cpu = device(method) == "cpu"
    if on_cpu and method != "echols":
        ours, walks = ours_cpu, cpu_walks or walks
    env = dict(
        os.environ,
        # CPU methods must not touch any GPU; the CPU port gets one thread per assigned core
        # through -threads (it uses std::thread, not OpenMP).
        CUDA_VISIBLE_DEVICES="" if on_cpu else gpu,
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
    )
    stages = METHODS.get(method, {}).get("stages")
    if stages and (iters is not None or checkpoint_iters is not None or seconds is None):
        raise ValueError(f"{method}: staged portfolios run in timed mode only")
    states, attempts, stuck = [], [], []
    monitor = None
    if monitor_interval is not None:
        monitor = TrialMonitor(
            directory,
            cpus[:workers] if on_cpu else cpus,
            gpu=None if on_cpu else gpu,
            interval=monitor_interval,
            sampler_cpus=sampler_cpus,
        )
    start = time.monotonic()
    wall_start = time.time()
    limit = seconds if seconds is not None and checkpoint_iters is None else float("inf")
    if wall_deadline is not None:
        limit = min(limit, max(0.0, wall_deadline - start))
    deadline = start + limit
    record = dict(
        case=case["id"],
        suite=case["suite"],
        method=method,
        seed=seed,
        seconds=seconds,
        target=target,
        input_sha256=case["sha256"],
        status="TIMEOUT",
        elapsed_seconds=None,
        success_seconds=None,
        device=device(method),
        cpu_workers=workers if on_cpu else 0,
        host_cpus=cpus,
        walks=None if method == "echols" else walks,
        attempts=attempts,
    )
    if wall_deadline is not None:
        record["search_started_monotonic"] = start
    if iters is not None:
        record["iters"] = iters
    if checkpoint_iters is not None:
        record["checkpoint_iters"] = checkpoint_iters

    def spawn(worker, attempt):
        rng_seed = (seed + worker * 0x9E3779B9 + attempt * 0x85EBCA6B) & 0xFFFFFFFF
        if method == "echols":
            work = directory / f"worker{worker}" / f"attempt{attempt}"
            work.mkdir(parents=True)
            (work / "codes").mkdir()
            command = [str(echols), "--seed", case["path"], "--distance", str(d), "--rng-seed", str(rng_seed)]
            output = work / "codes" / f"{n}_{d}_{w}_{target}.txt"
            affinity = [cpus[worker]]
        else:
            work = directory
            output = work / "raw.positions"
            flags = (stages[attempt] if stages else METHODS[method]["args"]).copy()
            if stages:
                # Each stage but the last gets an equal share; the last gets what is left.
                share = seconds / len(stages) if attempt < len(stages) - 1 else deadline - time.monotonic()
                budget = ["-iters", "1e12", "-time", f"{max(share, 0.0):.3f}"]
            elif iters is None and checkpoint_iters is None:
                # The harness deadline ends the search if the solver's own timer runs late.
                budget = ["-iters", "1e12", "-time", str(seconds)]
            else:
                budget = ["-deterministic"]
                if checkpoint_iters is None:
                    budget += ["-iters", str(iters)]
                else:
                    budget += [
                        "-checkpoint-iters",
                        str(checkpoint_iters),
                        "-checkpoint-seconds",
                        str(seconds),
                    ]
                if "-dcore" in flags:
                    index = flags.index("-dcore")
                    flags[index : index + 2] = [
                        "-dcore-iters",
                        str(dcore_iters),
                        "-pool-iters",
                        str(pool_iters),
                    ]
            command = [
                str(ours),
                str(n),
                str(d),
                str(w),
                str(target),
                *flags,
                *(["-threads", str(workers)] if on_cpu else []),
                "-init",
                case["path"],
                "-keep",
                str(case["initial"]),
                "-seed",
                str(seed),
                "-walks",
                str(walks),
                *budget,
                "-restart",
                "20000",
                "-o",
                str(output),
            ]
            affinity = cpus
        log = work / ("stdout.log" if method == "echols" or attempt == 0 else f"stdout.attempt{attempt}.log")
        process = launch(command, work, log, affinity, env)
        info = dict(
            worker=worker,
            attempt=attempt,
            rng_seed=rng_seed,
            command=command,
            cwd=str(work),
            log=str(log),
            started_seconds=time.monotonic() - start,
            pid=process.pid,
            returncode=None,
        )
        attempts.append(info)
        return dict(process=process, info=info, output=output, work=work)

    winner = candidate = None
    try:
        for worker in range(workers if method == "echols" else 1):
            if time.monotonic() >= deadline:
                break
            states.append(spawn(worker, 0))
        while states and time.monotonic() < deadline:
            for index, state in enumerate(states):
                if state is None:
                    continue
                rc = state["process"].poll()
                if rc is None:
                    continue
                state["info"]["returncode"] = rc
                state["info"]["finished_seconds"] = time.monotonic() - start
                output = state["output"]
                if output.exists():
                    detected = time.monotonic() - start
                    if detected <= limit:
                        # Validated only after every solver is stopped and monitoring has ended,
                        # so a slow pairwise check neither extends the search nor the window.
                        candidate = output
                        published_seconds = (
                            min(detected, max(0.0, output.stat().st_mtime - wall_start))
                            if checkpoint_iters is not None
                            else detected
                        )
                        record.update(status="SUCCESS", success_seconds=published_seconds)
                        break
                    # Full output exists but was only observed after the deadline.
                    # The finalizer checks its timestamp after stopping all workers.
                    record["status"] = "TIMEOUT"
                    return record
                if method != "echols":
                    log = Path(state["info"]["log"]).read_text(errors="replace")
                    normal = rc == 1 and re.search(r"RESULT found=0\b", log)
                    attempt = state["info"]["attempt"]
                    if normal and stages and attempt + 1 < len(stages) and time.monotonic() < deadline:
                        states[index] = spawn(0, attempt + 1)
                        continue
                    record.update(status="NOT_FOUND" if normal else "ERROR", returncode=rc)
                    if not normal:
                        record["reason"] = "solver exited without a verified certificate; inspect stdout.log"
                    return record
                log = Path(state["info"]["log"]).read_text(errors="replace")
                results = re.findall(r"^SBSTResult (.*)$", log, re.M)
                result = json.loads(results[-1]) if results else {}
                if (
                    rc not in (0, 1)
                    or result.get("success") is not False
                    or result.get("reason") not in ("no_improvement", "no_additional_word")
                ):
                    record.update(
                        status="ERROR",
                        reason="upstream exited abnormally or reported an input/runtime error",
                        returncode=rc,
                    )
                    return record
                if not terminate(state["process"], reap_seconds):
                    stuck.append(state["process"].pid)
                states[index] = None
                if result.get("reason") == "no_additional_word":
                    continue
                if time.monotonic() < deadline:
                    states[index] = spawn(state["info"]["worker"], state["info"]["attempt"] + 1)
            if candidate is not None:
                break
            if all(state is None for state in states):
                record["status"] = "NOT_FOUND"
                break
            time.sleep(max(0, min(0.02, deadline - time.monotonic())))
    finally:
        record["search_seconds"] = time.monotonic() - start
        for state in states:
            if state is not None:
                # Only an output that exists before the stop signal can count (see below).
                state["output_before_stop"] = state["output"].exists()
                # cwsa stops searching on SIGTERM and prints its RESULT line (best, bestEver);
                # the grace only lets it write that out. Nothing it finds after the deadline
                # counts: success needs detection, or a certificate file, by the deadline.
                grace = 0.2 if method == "echols" else RESULT_GRACE
                if not terminate(state["process"], reap_seconds, grace):
                    stuck.append(state["process"].pid)
                state["info"]["returncode"] = state["process"].returncode
        record["elapsed_seconds"] = time.monotonic() - start
        if iters is not None or checkpoint_iters is not None:
            record["wall_seconds"] = record["elapsed_seconds"]
        record["cleanup_seconds"] = record["elapsed_seconds"] - record["search_seconds"]
        if stuck:
            # The process may still hold the GPU or cores; later trials would not be comparable.
            record.update(
                stuck_pids=stuck,
                infrastructure_error="solver process(es) still alive after SIGKILL (stuck in a driver?)",
            )
            if candidate is None:
                record.update(status="ERROR", reason=record["infrastructure_error"])
        if monitor is not None:
            # Before verification: verify.py is a child too and must not count as solver CPU time.
            record["monitor"] = monitor.stop([a["pid"] for a in attempts], workers)
            status, interference, unknown = assess(record["monitor"], max_foreign_cpu)
            record.update(interference_status=status, interference=interference, monitor_unknown=unknown)
        if method != "echols" and attempts:
            try:
                record.update(parse_cwsa_log(Path(attempts[-1]["log"]).read_text(errors="replace")))
            except OSError:
                pass
            if not METHODS[method].get("best_ever"):
                record["best_ever"] = None  # not a historical best in this mode; see METHODS
        validation_start = time.monotonic()
        if candidate is not None:
            try:
                winner = certificate(candidate, case, method == "echols")
            except (ValueError, OSError) as error:
                record.update(status="INVALID", reason=str(error), success_seconds=None)
        # A certificate may have been saved just before the deadline, before process exit.
        if winner is None and limit != float("inf") and record["status"] == "TIMEOUT":
            for state in states:
                # Written after SIGTERM means after the deadline, whatever its mtime says: mtimes
                # come from a coarse clock that can lag a few ms behind time.time().
                if state is None or not state.get("output_before_stop"):
                    continue
                if not published_by(state["output"], wall_start + limit):
                    continue
                try:
                    winner = certificate(state["output"], case, method == "echols")
                except (OSError, ValueError):
                    continue
                record.update(
                    status="SUCCESS",
                    success_seconds=limit,
                    time_note="valid certificate saved by deadline; detection censored at budget",
                )
                break
        if winner is not None:
            write_binary(directory / "certificate.txt", winner, n)
            output = directory / "certificate.positions"
            write_positions(output, winner, n, d, w)
            with (directory / "verification.log").open("w") as log:
                verified = subprocess.run(
                    [sys.executable, "-I", str(ROOT / "src/verify.py"), str(output)],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            if verified.returncode:
                record.update(status="INVALID", reason="independent verify.py failed", success_seconds=None)
            else:
                record.update(certificate=str(output), certificate_sha256=sha256(output))
        record["validation_seconds"] = time.monotonic() - validation_start
        if checkpoint_iters is not None:
            record["work_result"], record["time_result"] = checkpoint_results(
                record, checkpoint_iters, seconds
            )
    return record


PORTFOLIOS = {"portfolio_pt_dcore": ("pt", "dcore"), "portfolio_dcore_pt": ("dcore", "pt")}
STATUS_ORDER = {"clean": 0, "unknown": 1, "interference": 2}


def virtual_plan(plan):
    parents = collections.defaultdict(set)
    for job in plan:
        parents[(job["case"], job["seed"])].add(job["method"])
    return [
        dict(case=case, seed=seed, method=name)
        for (case, seed), methods in parents.items()
        for name, pair in PORTFOLIOS.items()
        if set(pair) <= methods
    ]


def virtual_portfolios(records):
    """Virtual sequential portfolios (proposal: half the budget for PT, half for D-core), derived
    from the pt and dcore trials of the same (case, seed) instead of being run. The second method
    starts from the seed code, as in its own trial; a run's first half is what that method alone
    does in its first half, since a seed fixes its trajectory. The restart overhead of a real
    portfolio is not counted. Only (case, seed) pairs where both trials are valid are derived."""
    valid = {(r["case"], r.get("seed"), r["method"]): r for r in records if r["status"] in VALID_RESULTS}
    derived = []
    for name, (first, second) in PORTFOLIOS.items():
        for (case, seed, method), a in sorted(valid.items(), key=lambda item: str(item[0])):
            b = valid.get((case, seed, second))
            if method != first or b is None:
                continue
            half = a["seconds"] / 2
            ta, tb = (r["success_seconds"] if r["status"] == "SUCCESS" else float("inf") for r in (a, b))
            used = [a] if ta <= half else [a, b]
            tts = ta if ta <= half else half + tb if tb <= half else None
            worst = max((status_of(r) for r in used), key=STATUS_ORDER.get)
            derived.append(
                dict(
                    case=case,
                    suite=a["suite"],
                    method=name,
                    seed=seed,
                    seconds=a["seconds"],
                    target=a.get("target"),
                    walks=a.get("walks"),
                    status="SUCCESS" if tts is not None else "TIMEOUT",
                    success_seconds=tts,
                    virtual=True,
                    derived_from=[f"{r['method']} seed {seed}" for r in used],
                    interference_status=worst,
                    interference=[x for r in used for x in r.get("interference", [])],
                    monitor_unknown=[x for r in used for x in r.get("monitor_unknown", [])],
                )
            )
    return derived


def median_tts(valid):
    """Median time-to-solution over valid trials, unsolved ones counted as infinite; inf means
    half or fewer were solved (shown as > budget)."""
    times = [r["success_seconds"] if r["status"] == "SUCCESS" else float("inf") for r in valid]
    return statistics.median(times) if times else None


def format_tts(value, budget):
    if value is None:
        return "—"
    return f"> {budget:g}" if value == float("inf") else f"{value:.3f}"


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def pairing(records, plan=None):
    """Check that the comparison is paired: on every target, every method has a valid result on
    exactly the same seeds, and that is every planned seed. Equal valid-run counts are not enough
    (PT valid on seed 1 and Echols on seed 2 would compare different inputs).

    Returns (problems per target, planned (case, seed, method) with no result yet). Uses the
    plan from provenance when available; legacy records without seeds cannot be checked.
    """
    if plan is None:
        if not records or any("seed" not in r for r in records):
            return [], []
        plan = [dict(case=r["case"], seed=r["seed"], method=r["method"]) for r in records]
    done = collections.defaultdict(list)
    for r in records:
        done[(r["case"], r.get("seed"), r["method"])].append(r["status"])
    pending = [j for j in plan if (j["case"], j["seed"], j["method"]) not in done]
    cases = collections.defaultdict(lambda: (set(), set()))
    for job in plan:
        cases[job["case"]][0].add(job["method"])
        cases[job["case"]][1].add(job["seed"])
    problems = []
    for case, (methods, seeds) in sorted(cases.items()):
        valid = {
            m: {s for s in seeds if any(x in VALID_RESULTS for x in done.get((case, s, m), []))}
            for m in sorted(methods)
        }
        paired = set.intersection(*valid.values())
        if paired != seeds or any(v != paired for v in valid.values()):
            detail = ", ".join(f"{m} valid on seeds {sorted(v)}" for m, v in valid.items())
            problems.append(f"{case}: {len(paired)}/{len(seeds)} seeds valid for every method ({detail})")
    return problems, pending


def status_of(record):
    """clean / interference / unknown; records from before monitoring existed are unknown."""
    if record.get("interference_status"):
        return record["interference_status"]
    return "interference" if record.get("interference") else "unknown"


def report(out, slow_fraction=None):
    records = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines() if line.strip()]
    provenance_path = out / "provenance.json"
    provenance = json.loads(provenance_path.read_text()) if provenance_path.exists() else {}
    arguments = provenance.get("arguments", {})
    fixed = arguments.get("iters") is not None or any(r.get("iters") is not None for r in records)
    checkpoint = arguments.get("checkpoint_iters") is not None or any(
        r.get("checkpoint_iters") is not None for r in records
    )
    if checkpoint:
        records = [dict(r, status=r.get("time_result", r["status"])) for r in records]
    if not fixed and not checkpoint:
        records += virtual_portfolios(records)
    grouped = collections.defaultdict(list)
    for row in records:
        grouped[(row["suite"], row["case"], row["method"])].append(row)
    planned = collections.Counter()
    if slow_fraction is None:
        slow_fraction = arguments.get("slow_fraction", 0.9)
    # Throughput outliers are informational only. A run's average moves/s also drops with early
    # success (start-up dominates), D-core pauses and pool searches, so it is not evidence of
    # interference and must not decide which trials to drop; compare hardware throughput with a
    # fixed-window measurement instead.
    for rows in grouped.values():
        rates = [r["moves_per_second"] for r in rows if r.get("moves_per_second")]
        if len(rates) < 3:
            continue
        median = statistics.median(rates)
        for r in rows:
            if r.get("moves_per_second") and r["moves_per_second"] < slow_fraction * median:
                r["throughput_outlier"] = (
                    f"moves/s {r['moves_per_second']:.3g} < {slow_fraction:g} x group median {median:.3g}"
                )
    if provenance:
        suites = {case["id"]: case["suite"] for case in provenance["cases"]}
        plan = provenance["plan"]
        for job in plan if fixed or checkpoint else plan + virtual_plan(plan):
            key = (suites[job["case"]], job["case"], job["method"])
            planned[key] += 1
            grouped[key]  # Retain groups with no finished trials after interruption.
    table = []
    for (suite, case, method), rows in sorted(grouped.items()):
        valid = [r for r in rows if r["status"] in VALID_RESULTS]
        solved = [r for r in valid if r["status"] == "SUCCESS"]
        par2 = (
            sum(r["success_seconds"] if r["status"] == "SUCCESS" else 2 * r["seconds"] for r in valid)
            / len(valid)
            if valid and not fixed
            else None
        )
        count = planned[(suite, case, method)] or len(rows)
        complete = len(valid) == count
        table.append(
            dict(
                suite=suite,
                case=case,
                method=method,
                planned=count,
                pending=count - len(rows),
                valid_runs=len(valid),
                successes=len(solved),
                unavailable=sum(r["status"] == "UNAVAILABLE" for r in rows),
                errors=sum(r["status"] in ("ERROR", "INVALID") for r in rows),
                success_rate=len(solved) / count if count else None,
                valid_success_rate=len(solved) / len(valid) if valid else None,
                complete=complete,
                median_tts_seconds=median_tts(valid) if complete and not fixed else None,
                par2_seconds=par2 if complete else None,
                mean_success_seconds=sum(r["success_seconds"] for r in solved) / len(solved)
                if solved
                else None,
                interference=sum(status_of(r) == "interference" for r in valid),
                unknown=sum(status_of(r) == "unknown" for r in valid),
                throughput_outliers=sum(bool(r.get("throughput_outlier")) for r in valid),
                mean_moves_per_second=mean(r.get("moves_per_second") for r in valid),
                mean_effective_cpu_utilization=mean(
                    r.get("monitor", {}).get("effective_cpu_utilization") for r in valid
                ),
                max_foreign_cpu_fraction=max(
                    (r["monitor"]["foreign_cpu_fraction"] for r in valid if r.get("monitor")), default=None
                ),
            )
        )
        if fixed:
            wall_times = [r["wall_seconds"] for r in valid if r.get("wall_seconds") is not None]
            table[-1]["median_wall_seconds"] = statistics.median(wall_times) if wall_times else None
        if checkpoint:
            observed = [r for r in rows if r.get("work_result") in VALID_RESULTS]
            successes = sum(r["work_result"] == "SUCCESS" for r in observed)
            table[-1].update(
                checkpoint_observed=len(observed),
                checkpoint_successes=successes,
                checkpoint_success_rate=successes / len(observed) if observed else None,
                checkpoint_censored=sum(r.get("work_result") == "CENSORED" for r in rows),
            )
    with (out / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]) if table else ["case"])
        writer.writeheader()
        writer.writerows(table)
    budget = arguments.get("seconds") or max((r.get("seconds") or 0 for r in records), default=0)
    lines = ["# Benchmark results", ""]
    unavailable = sorted({r["method"] for r in table if r["unavailable"]})
    unpaired, pending = pairing(records, provenance.get("plan"))
    stuck = [r for r in records if r.get("stuck_pids")]
    if unavailable or unpaired or pending or stuck or any(not r["complete"] for r in table):
        lines += ["**INCOMPLETE COMPARISON — do not rank methods from this report.**", ""]
        if unavailable:
            lines.append(f"- Unavailable method(s): {', '.join(unavailable)}.")
        if pending:
            lines.append(f"- {len(pending)} planned trial(s) have no result yet.")
        lines += [f"- Not fully paired: {problem}." for problem in unpaired]
        if stuck:
            pids = sorted({p for r in stuck for p in r["stuck_pids"]})
            lines.append(
                f"- Aborted: solver PID(s) {pids} could not be reaped; remaining trials are pending."
            )
        lines.append("")
    lines += [
        f"Recorded trials: {len(records)} / {sum(r['planned'] for r in table)} planned. Pending: {sum(r['pending'] for r in table)}.",
        "",
    ]
    if fixed:
        lines += [
            "Deterministic fixed work uses moves per walk or LNS repair attempts as the budget.",
            "Wall time includes process startup, initialization, profiling, search and output.",
            "Independent certificate validation is timed separately. Wall time is descriptive.",
            "Success rate uses all planned trials. The median wall time uses valid trials.",
            "",
        ]
    elif checkpoint:
        lines += [
            "Each trial runs until it finds a verified solution or reaches both checkpoints.",
            f"Time-based success, TTS and PAR-2 use the {budget:g} s checkpoint; "
            "solutions published later do not count for it.",
            "The work checkpoint counts moves per walk or LNS repairs. "
            "Its success rate is based on observed work outcomes.",
            "Censored work outcomes are reported separately. Independent validation is timed separately.",
            "",
        ]
    else:
        lines += [
            "Same input certificate and target; end-to-end wall-clock budget includes seeding, enumeration,",
            "process startup and CPU restarts. Independent validation runs outside the search budget.",
            "CPU core(s) versus GPU + host core(s): system comparison, not an equal-hardware speedup.",
            "",
            "Median TTS = median time-to-solution, unsolved trials counted as infinite (> budget when",
            "half or fewer are solved). PAR-2 = success time, or 2 × budget for TIMEOUT / NOT_FOUND.",
            "Success rate uses all planned trials, including pending / ERROR / INVALID / UNAVAILABLE;",
            "these are shown separately and are not algorithmic timeouts. Median TTS and PAR-2 are",
            "withheld for incomplete groups. valid_success_rate is diagnostic only, not a ranking metric.",
            "portfolio_pt_dcore / portfolio_dcore_pt are virtual: derived from the pt and dcore trials of",
            "the same seed (first method for half the budget, then the second from the seed code); not run,",
            "restart overhead not counted.",
        ]
    time_column = "median wall time (s)" if fixed else "median TTS (s)"
    columns = (
        f"| suite | target | method | solved / planned | {time_column} | "
        "interference | unknown | unavailable | errors | pending |"
    )
    separators = "|---|---|---|" + "---:|" * 7
    if not fixed:
        columns += " PAR-2 (s) |"
        separators += "---:|"
    if checkpoint:
        columns += " work solved / observed | work censored |"
        separators += "---:|---:|"
    lines += [
        "No statistical significance claim; seeds are repeated measurements within each target.",
        "",
        "Every valid trial is clean, interference (foreign CPU load on its assigned cores or a",
        "foreign GPU compute process) or unknown (window too short, sampler failure, unmatched PIDs).",
        "All are still counted below; re-run interference and unknown trials into a new --out and",
        "compare before reporting. Throughput outliers (moves/s below the group median) are listed",
        "for information only: early success and D-core pauses lower a run's average too.",
        "",
        columns,
        separators,
    ]
    for row in table:
        par2 = "—" if row["par2_seconds"] is None else f"{row['par2_seconds']:.3f}"
        tts = format_tts(row["median_tts_seconds"], budget)
        if fixed:
            wall_time = row["median_wall_seconds"]
            tts = "—" if wall_time is None else f"{wall_time:.3f}"
        line = (
            f"| {row['suite']} | {row['case']} | {row['method']} | {row['successes']}/{row['planned']} | "
            f"{tts} | {row['interference']} | {row['unknown']} | {row['unavailable']} | "
            f"{row['errors']} | {row['pending']} |"
        )
        if not fixed:
            line += f" {par2} |"
        if checkpoint:
            line += f" {row['checkpoint_successes']}/{row['checkpoint_observed']} | {row['checkpoint_censored']} |"
        lines.append(line)
    flagged = [
        r
        for r in records
        if r["status"] in VALID_RESULTS and (status_of(r) != "clean" or r.get("throughput_outlier"))
    ]
    if flagged:
        lines += [
            "",
            "## Trials to review",
            "",
            "| target | seed | method | status | monitor | reasons |",
            "|---|---:|---|---|---|---|",
        ]
        for r in sorted(flagged, key=lambda r: (r["case"], r.get("seed", 0), r["method"])):
            reasons = [*r.get("interference", []), *r.get("monitor_unknown", [])]
            if r.get("throughput_outlier"):
                reasons.append(f"throughput outlier (info): {r['throughput_outlier']}")
            lines.append(
                f"| {r['case']} | {r.get('seed', '')} | {r['method']} | {r['status']} | {status_of(r)} | {'; '.join(reasons) or '—'} |"
            )
    lines += [
        "",
        "Raw commands, CPU affinity and every attempt are retained in results.jsonl and each trial/result.json.",
        "Machine, binary/source hashes, fixed inputs, plan and upstream revision are retained in provenance.json.",
        "",
    ]
    (out / "REPORT.md").write_text("\n".join(lines))
    return table


def assigned_cases(path, selection, manifest_cases):
    owner, card, queue = selection
    targets = {case["id"]: case["target"] for case in manifest_cases}
    picked = set()
    seen = set()
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            case_id = row["case_id"]
            if case_id in seen or targets.get(case_id) != int(row["target"]):
                raise ValueError(f"duplicate, unknown or mismatched assignment for {case_id}")
            seen.add(case_id)
            if (row["owner"], row["gpu"], row["queue"]) == (owner, card, queue):
                picked.add(case_id)
    if seen != targets.keys():
        raise ValueError("assignment table does not cover the entire manifest")
    if not picked:
        raise ValueError("no cases match the assignment")
    return picked


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--manifest", type=Path, help="default: 117 smaller codes; --suite alone selects legacy manifest"
    )
    p.add_argument(
        "--suite",
        help="comma-separated suites, or all (excluding smoke); default: all selected manifest cases",
    )
    selection = p.add_mutually_exclusive_group()
    selection.add_argument("--cases", help="comma-separated case IDs (overrides --suite)")
    selection.add_argument("--assignment", help="Phase 1 owner:GPU:queue from the assignment table")
    p.add_argument("--assignments", type=Path, default=PHASE1_ASSIGNMENTS)
    p.add_argument(
        "--methods", help="default: echols,pt_dcore for time, or the five Phase 1 GPU methods for work"
    )
    p.add_argument(
        "--pairs",
        help="run method pairs concurrently on the same GPU, case and seed, e.g. gpu_tabu:dcore_b1m,pt:pt_dcore_b1m; "
        "--cpu-workers is split evenly between the two trials of a pair",
    )
    p.add_argument("--seeds", default="1,2,3,4,5")
    budget = p.add_mutually_exclusive_group()
    budget.add_argument("--seconds", type=float, help="wall-clock limit (default: 300)")
    budget.add_argument("--iters", type=int, help="deterministic moves per walk or LNS repairs")
    p.add_argument(
        "--checkpoint-iters",
        type=int,
        help="with --seconds, continue deterministic search until both checkpoints",
    )
    p.add_argument("--dcore-iters", type=int, help="fixed-work D-core interval (default: 20000)")
    p.add_argument("--pool-iters", type=int, help="fixed-work pool moves per walk (default: 5000)")
    p.add_argument(
        "--cpu-workers",
        type=int,
        default=1,
        help="cores N: SBST workers, threads of CPU methods (-threads N), and host CPU affinity of GPU methods",
    )
    p.add_argument(
        "--cpus",
        help="explicit CPU ids for the N cores, e.g. 0-7 or 0,2,4,6 (default: N allowed CPUs on distinct physical cores, SMT siblings only if needed); "
        "prefer idle physical cores on a shared machine",
    )
    p.add_argument("--walks", type=int, default=2048)
    p.add_argument("--cpu-walks", type=int, help="walks for CPU methods (default: --walks)")
    p.add_argument("--gpu", help="GPU index/UUID (default: the assigned GPU or 0)")
    p.add_argument("--echols-bin", type=Path, default=ROOT / "bin/echols_seed")
    p.add_argument("--ours-bin", type=Path, default=ROOT / "bin/cwsa")
    p.add_argument(
        "--ours-cpu-bin", type=Path, default=ROOT / "bin/cwsa_cpu", help="CPU port of cwsa (src/cwsa_cpu.cpp)"
    )
    p.add_argument(
        "--monitor-interval",
        type=float,
        default=1.0,
        help="GPU sampling period in seconds, >= 0.1 (0 disables GPU sampling: GPU trials are then "
        "judged unknown, never clean)",
    )
    p.add_argument(
        "--max-foreign-cpu",
        type=float,
        default=0.10,
        help="flag a trial when other processes used more than this share of its assigned cores",
    )
    p.add_argument(
        "--slow-fraction",
        type=float,
        default=0.9,
        help="list a trial as a throughput outlier (information only, not interference) when its "
        "moves/s is below this fraction of its (target, method) median",
    )
    p.add_argument(
        "--allow-unavailable",
        action="store_true",
        help="run even if a method's binary or GPU is unavailable (its trials become UNAVAILABLE and "
        "the report is marked incomplete); by default the harness refuses to start",
    )
    p.add_argument(
        "--reap-seconds",
        type=float,
        default=10.0,
        help="wait this long for a killed solver to exit; if it does not, stop the whole benchmark",
    )
    p.add_argument("--out", type=Path)
    p.add_argument("--dry-run", action="store_true", help="save the plan and provenance, execute no solvers")
    p.add_argument("--report", type=Path, help="regenerate report for an existing result directory")
    a = p.parse_args()
    if a.report:
        report(a.report.resolve())
        return
    selection = a.assignment.split(":") if a.assignment else None
    if selection is not None:
        if len(selection) != 3 or not all(selection):
            p.error("--assignment expects owner:GPU:queue, for example local:0:1")
        if a.suite or a.iters is not None:
            p.error("--assignment selects a Phase 1 checkpoint batch; use --cases for other protocols")
        a.manifest = a.manifest or PHASE1_MANIFEST
        a.checkpoint_iters = 100000 if a.checkpoint_iters is None else a.checkpoint_iters
    a.gpu = a.gpu or (selection[1] if selection else "0")
    if a.checkpoint_iters is not None and a.iters is not None:
        p.error("--checkpoint-iters and --iters are mutually exclusive")
    deterministic = a.iters is not None or a.checkpoint_iters is not None
    if a.iters is None:
        a.seconds = 300 if a.seconds is None else a.seconds
    if not deterministic:
        if a.dcore_iters is not None or a.pool_iters is not None:
            p.error("D-core iteration controls require --iters or --checkpoint-iters")
    else:
        a.dcore_iters = 20000 if a.dcore_iters is None else a.dcore_iters
        a.pool_iters = 5000 if a.pool_iters is None else a.pool_iters
        if not (
            (a.iters is None or 0 < a.iters <= 2**31 - 33)
            and (a.checkpoint_iters is None or 0 < a.checkpoint_iters < 2**31 - 33)
            and 0 < a.dcore_iters < 2**63
            and 0 <= a.pool_iters <= 2**31 - 33
        ):
            p.error("iteration budgets and checkpoints must be in range")
    pairs_with_methods = bool(a.pairs and a.methods)
    a.methods = a.methods or (PHASE1_GPU_METHODS if deterministic else "echols,pt_dcore")
    if selection is not None and (
        a.checkpoint_iters != 100000
        or a.seconds != 300
        or a.dcore_iters != 20000
        or a.pool_iters != 5000
        or a.methods != PHASE1_GPU_METHODS
        or a.seeds != "1,2,3,4,5"
        or a.walks != 2048
    ):
        p.error("--assignment uses the shared Phase 1 methods, seeds, walks and checkpoints")
    if a.manifest is None:
        a.manifest = (
            HERE / "manifest.json" if a.suite else ROOT / "data/datasets/old_codes/smaller_codes.json"
        )
    a.suite = a.suite or "all"
    pairs = None
    if a.pairs:
        pairs = [tuple(x.split(":")) for x in a.pairs.split(",")]
        if pairs_with_methods or any(len(x) != 2 or x[0] == x[1] for x in pairs) or a.cpu_workers % 2:
            p.error("--pairs takes a:b,c:d (no --methods) and an even --cpu-workers")
        a.methods = ",".join(m for x in pairs for m in x)
    methods = a.methods.split(",")
    seeds = list(map(int, a.seeds.split(",")))
    allowed_cpus = sorted(os.sched_getaffinity(0))
    walks_ok = all(x >= 32 and x % 32 == 0 for x in [a.walks, a.cpu_walks or a.walks])
    if (a.seconds is not None and not 0 < a.seconds < float("inf")) or (
        not 1 <= a.cpu_workers <= len(allowed_cpus) or not walks_ok
    ):
        p.error(
            "need positive seconds, 1 <= cpu-workers <= allowed CPUs, and walks a positive multiple of 32"
        )
    if (
        not (a.monitor_interval == 0 or a.monitor_interval >= MIN_SAMPLE_INTERVAL)
        or not 0 <= a.max_foreign_cpu <= 1
        or not 0 < a.slow_fraction <= 1
        or a.reap_seconds <= 0
    ):
        p.error(
            f"need monitor-interval 0 or >= {MIN_SAMPLE_INTERVAL:g} (nvidia-smi samples at most every "
            "100 ms), 0 <= max-foreign-cpu <= 1, 0 < slow-fraction <= 1, reap-seconds > 0"
        )
    if a.cpus:
        try:
            cpus = []
            for part in a.cpus.split(","):
                lo, _, hi = part.partition("-")
                cpus.extend(range(int(lo), int(hi or lo) + 1))
        except ValueError:
            p.error("--cpus: comma-separated ids or ranges, e.g. 0-7 or 0,2,4,6")
        if not len(cpus) == len(set(cpus)) == a.cpu_workers or not set(cpus) <= set(allowed_cpus):
            p.error("--cpus must list exactly --cpu-workers distinct CPUs (no repeats) this process may use")
    else:
        cpus = spread_cpus(allowed_cpus, a.cpu_workers)
    if (
        not methods
        or len(set(methods)) != len(methods)
        or any(m not in ["echols", *METHODS] for m in methods)
    ):
        p.error(f"methods: {','.join(['echols', *METHODS])} (no duplicates)")
    if not seeds or len(set(seeds)) != len(seeds) or any(s < 0 or s > 0xFFFFFFFF for s in seeds):
        p.error("seeds must be distinct unsigned 32-bit integers")
    if a.iters is not None and "echols" in methods:
        p.error("Echols requires a separate --seconds run")
    if a.checkpoint_iters is not None and any(device(method) != "gpu" for method in methods):
        p.error("--checkpoint-iters requires GPU methods")
    manifest = json.loads(a.manifest.read_text())
    requested = set(a.cases.split(",")) if a.cases else None
    if selection is not None:
        try:
            requested = assigned_cases(a.assignments, selection, manifest["cases"])
        except (OSError, KeyError, ValueError) as error:
            p.error(f"invalid assignment: {error}")
    suites = set(a.suite.split(","))
    cases = (
        [c.copy() for c in manifest["cases"] if c["id"] in requested]
        if requested
        else [
            c.copy()
            for c in manifest["cases"]
            if c["suite"] in suites or ("all" in suites and c["suite"] != "smoke")
        ]
    )
    if not cases or (requested and requested != {c["id"] for c in cases}):
        p.error("no cases selected, or unknown case IDs")
    for case in cases:
        path = a.manifest.resolve().parent / case["input"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", case["id"]):
            p.error("unsafe case ID")
        if sha256(path) != case["sha256"]:
            p.error(f"input hash mismatch: {path}")
        words = read_binary(path, case["n"])
        case["actual_min_distance"] = check(words, case["n"], case["d"], case["w"], case["initial"])
        if case["target"] != case["initial"] + 1:
            p.error("direct seed comparison needs target=initial+1")
        case["path"] = str(path)
    # Check every method before creating any output: a comparison with a missing method would
    # rank methods over different denominators.
    availability = {}
    a.echols_bin, a.ours_bin, a.ours_cpu_bin = (
        x.resolve() for x in (a.echols_bin, a.ours_bin, a.ours_cpu_bin)
    )
    # Update only repository-owned defaults; custom binaries remain caller-managed.
    targets = []
    for method in methods:
        binary = (
            a.echols_bin if method == "echols" else a.ours_cpu_bin if device(method) == "cpu" else a.ours_bin
        )
        default = ROOT / (
            "bin/echols_seed"
            if method == "echols"
            else "bin/cwsa_cpu"
            if device(method) == "cpu"
            else "bin/cwsa"
        )
        if binary == default and str(default.relative_to(ROOT)) not in targets:
            targets.append(str(default.relative_to(ROOT)))
    if targets:
        build = subprocess.run(["make", *targets], cwd=ROOT, capture_output=True, text=True)
        if build.returncode:
            p.error("default binary build failed:\n" + build.stdout + build.stderr)
    gpu_info = gpu_details = None
    if any(device(m) == "gpu" for m in methods):
        gpu_info = query(
            ["nvidia-smi", "-i", a.gpu, "--query-gpu=name,uuid,driver_version", "--format=csv,noheader"]
        )
        if gpu_info:
            gpu_details = query(
                [
                    "nvidia-smi",
                    "-i",
                    a.gpu,
                    "--query-gpu=memory.total,power.limit,clocks.max.sm,pcie.link.gen.current,pcie.link.width.current",
                    "--format=csv",
                ]
            )
    for method in methods:
        binary = (
            a.echols_bin if method == "echols" else a.ours_cpu_bin if device(method) == "cpu" else a.ours_bin
        )
        availability[method] = (
            "binary missing/not executable"
            if not os.access(binary, os.X_OK)
            else "nvidia-smi cannot access the selected GPU"
            if device(method) == "gpu" and not gpu_info
            else None
        )
    if "echols" in methods and not availability["echols"]:
        try:
            capability = subprocess.run(
                [str(a.echols_bin), "--capabilities"], capture_output=True, text=True, timeout=5
            )
            if (
                capability.returncode
                or "echols-seed explicit-distance-v1" not in capability.stdout.splitlines()
            ):
                availability["echols"] = "unsupported explicit-distance interface; use bin/echols_seed"
        except (OSError, subprocess.TimeoutExpired):
            availability["echols"] = "explicit-distance capability probe failed"
        if availability["echols"]:
            # Wrong distance semantics must never be silently allowed, including dry runs.
            p.error(availability["echols"])
    missing = {m: r for m, r in availability.items() if r}
    if missing and not (a.allow_unavailable or a.dry_run):
        p.error(
            "unavailable: "
            + "; ".join(f"{m} ({r})" for m, r in missing.items())
            + ". Fix them, or pass --allow-unavailable for a deliberately incomplete run."
        )
    out = (
        a.out or HERE / "results" / (datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + f"_{os.getpid()}")
    ).resolve()
    if out.exists():
        p.error(f"output already exists; choose a new --out: {out}")
    out.mkdir(parents=True)
    (out / "inputs").mkdir()
    for case in cases:
        destination = out / "inputs" / (case["id"] + ".txt")
        shutil.copyfile(case["path"], destination)
        case["path"] = str(destination)
    siblings = smt_siblings(cpus)
    if siblings:
        print(f"warning: assigned CPUs share physical cores (SMT siblings): {siblings}", flush=True)
    plan = []
    for case in cases:
        for seed in seeds:
            if pairs:
                order = pairs.copy()
                random.Random(f"{case['id']}:{seed}").shuffle(order)
                plan.extend(
                    dict(case=case["id"], seed=seed, method=method, pair=":".join(pair))
                    for pair in order
                    for method in pair
                )
                continue
            order = methods.copy()
            random.Random(f"{case['id']}:{seed}").shuffle(order)
            plan.extend(dict(case=case["id"], seed=seed, method=method) for method in order)
    upstream_path = ROOT / manifest["upstream"]["path"]

    def git(*args):
        try:
            return subprocess.check_output(
                ["git", "-C", str(upstream_path), *args], text=True, stderr=subprocess.DEVNULL
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    def repo(*args):
        try:
            return subprocess.check_output(
                ["git", "-C", str(ROOT), *args], text=True, stderr=subprocess.DEVNULL
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    # Harness and nvidia-smi samplers stay off the solver cores, and off their SMT siblings, when
    # spare cores exist; otherwise they fall back to any non-solver core, then to the solver cores.
    shared_core = {s for c in cpus for s in thread_siblings(c)}
    spare_cpus = [c for c in allowed_cpus if c not in shared_core] or [
        c for c in allowed_cpus if c not in cpus
    ]
    provenance = dict(
        arguments=vars(a),
        cases=cases,
        plan=plan,
        allowed_cpus=allowed_cpus,
        assigned_cpus=cpus,
        assigned_smt_siblings=siblings,
        harness_cpus=spare_cpus or cpus,
        harness_shares_solver_physical_cores=bool(set(spare_cpus or cpus) & shared_core),
        cpu_model=cpu_model(),
        cpu_count=os.cpu_count(),
        gpu_info=gpu_info,
        gpu_details=gpu_details,
        availability=availability,
        hostname=os.uname().nodename,
        python=sys.version,
        repo_commit=repo("rev-parse", "HEAD"),
        repo_changes=repo("status", "--porcelain", "--untracked-files=no"),
        manifest_sha256=sha256(a.manifest),
        assignments_sha256=sha256(a.assignments) if selection is not None else None,
        upstream_expected=manifest["upstream"],
        upstream_actual=git("rev-parse", "HEAD"),
        upstream_tracked_changes=git("status", "--porcelain", "--untracked-files=no"),
        hashes={
            str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path): sha256(path)
            for path in [
                a.echols_bin,
                a.ours_bin,
                a.ours_cpu_bin,
                ROOT / "src/cwsa.cu",
                ROOT / "src/cwsa_cpu.cpp",
                ROOT / "src/code_io.h",
                ROOT / "Makefile",
                Path(__file__),
                HERE / "common.py",
                HERE / "seed_driver.c",
                HERE / "monitor.py",
            ]
            if path.exists()
        },
    )
    default_upstream_binary = ROOT / "bin/echols_seed"
    if (
        "echols" in methods
        and a.echols_bin == default_upstream_binary
        and (
            provenance["upstream_actual"] != manifest["upstream"]["commit"]
            or provenance["upstream_tracked_changes"]
        )
    ):
        p.error("default upstream binary requires the clean pinned checkout; run prepare.py first")
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2, default=str) + "\n")
    snapshot = dict(
        manifest,
        cases=[
            dict({k: v for k, v in case.items() if k != "path"}, input=f"inputs/{case['id']}.txt")
            for case in cases
        ],
    )
    (out / "manifest.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    description = (
        f"upper search budget {len(plan) * a.seconds / 3600:.2f} hours"
        if a.iters is None
        else f"fixed budget {a.iters} iterations per trial (moves per walk or LNS repairs)"
    )
    if a.checkpoint_iters is not None:
        description = f"dual checkpoints: {a.checkpoint_iters} iterations AND {a.seconds:g} seconds"
    print(f"Output: {out}\nPlan: {len(plan)} trials; {description}", flush=True)
    for method, reason in availability.items():
        if reason:
            print(f"{method}: UNAVAILABLE ({reason})", flush=True)
    if a.dry_run:
        return
    if spare_cpus:
        os.sched_setaffinity(0, spare_cpus)
    by_id = {c["id"]: c for c in cases}

    def execute(job, job_cpus):
        case = by_id[job["case"]]
        trial = out / "trials" / job["case"] / f"seed{job['seed']}" / job["method"]
        if availability[job["method"]]:
            trial.mkdir(parents=True)
            result = dict(
                **job,
                suite=case["suite"],
                seconds=a.seconds,
                target=case["target"],
                status="UNAVAILABLE",
                reason=availability[job["method"]],
                success_seconds=None,
            )
        else:
            try:
                result = run_trial(
                    case,
                    job["method"],
                    job["seed"],
                    trial,
                    a.seconds,
                    a.cpu_workers,
                    job_cpus,
                    a.walks,
                    a.gpu,
                    a.echols_bin,
                    a.ours_bin,
                    ours_cpu=a.ours_cpu_bin,
                    cpu_walks=a.cpu_walks,
                    monitor_interval=a.monitor_interval,
                    max_foreign_cpu=a.max_foreign_cpu,
                    sampler_cpus=spare_cpus or cpus,
                    reap_seconds=a.reap_seconds,
                    iters=a.iters,
                    dcore_iters=a.dcore_iters,
                    pool_iters=a.pool_iters,
                    checkpoint_iters=a.checkpoint_iters,
                )
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                trial.mkdir(parents=True, exist_ok=True)
                result = dict(
                    **job,
                    suite=case["suite"],
                    seconds=a.seconds,
                    target=case["target"],
                    status="ERROR",
                    reason=str(error),
                    success_seconds=None,
                )
        return trial, result

    global THREADED
    if pairs:
        THREADED = True
        half = a.cpu_workers // 2
        a.cpu_workers = half
        batches = [(plan[k], plan[k + 1]) for k in range(0, len(plan), 2)]
    else:
        batches = [(job,) for job in plan]
    with (out / "results.jsonl").open("a") as results:
        for batch in batches:
            if len(batch) == 2:
                with concurrent.futures.ThreadPoolExecutor(2) as pool:
                    futures = [
                        pool.submit(execute, job, cpus[k * half : (k + 1) * half])
                        for k, job in enumerate(batch)
                    ]
                    done = [future.result() for future in futures]
                for (_trial, result), other in zip(done, reversed(batch)):
                    result["paired_with"] = other["method"]
            else:
                done = [execute(batch[0], cpus)]
            for job, (trial, result) in zip(batch, done):
                if a.checkpoint_iters is not None and "work_result" not in result:
                    result.update(
                        checkpoint_iters=a.checkpoint_iters,
                        work_result=result["status"],
                        time_result=result["status"],
                    )
                (trial / "result.json").write_text(json.dumps(result, indent=2) + "\n")
                results.write(json.dumps(result) + "\n")
                results.flush()
                print(f"{job['case']} seed={job['seed']} {job['method']}: {result['status']}", flush=True)
                if result.get("stuck_pids"):
                    print(
                        f"ABORT: solver PID(s) {result['stuck_pids']} survived SIGKILL; remaining trials are "
                        "left pending. Check the GPU/driver before re-running into a new --out.",
                        file=sys.stderr,
                        flush=True,
                    )
            if any(result.get("stuck_pids") for _, result in done):
                break
    table = report(out)
    print(f"Report: {out / 'REPORT.md'}", flush=True)
    if any(r.get("stuck_pids") for r in map(json.loads, (out / "results.jsonl").read_text().splitlines())):
        raise SystemExit(3)
    if any(row["errors"] for row in table):
        raise SystemExit(2)


def interrupt(signum, frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupt)
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted; all active solver process groups stopped.", file=sys.stderr)
        raise SystemExit(130) from None
