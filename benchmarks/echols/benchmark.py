#!/usr/bin/env python3
"""Paired wall-clock comparison of unchanged Echols SBST and GPU cwsa methods."""

import argparse
import collections
import csv
import datetime
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from common import ROOT, check, read_binary, read_positions, sha256, write_binary, write_positions

HERE = Path(__file__).resolve().parent
METHODS = {
    "gpu_tabu": ["-tabu"],
    "pt": ["-pt", "0.3", "3.0"],
    "dcore": ["-dcore", "10"],
    "pt_dcore": ["-pt", "0.3", "3.0", "-dcore", "10"],
    "lns": ["-lns", "6"],
}
VALID_RESULTS = {"SUCCESS", "TIMEOUT", "NOT_FOUND"}


def terminate(process):
    """Kill the whole isolated process group, then reap the leader."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=0.2)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
    # A child could outlive its leader after the leader handled SIGTERM.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def launch(command, directory, log, cpus, env):
    def affinity():
        os.sched_setaffinity(0, cpus)

    with open(log, "wb") as output:
        return subprocess.Popen(
            command,
            cwd=directory,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            preexec_fn=affinity,
            env=env,
        )


def certificate(path, case, binary):
    words = read_binary(path, case["n"]) if binary else read_positions(path, case["n"], case["d"], case["w"])
    check(words, case["n"], case["d"], case["w"])
    if len(words) < case["target"]:
        raise ValueError(f"certificate size {len(words)} < target {case['target']}")
    return words


def run_trial(case, method, seed, directory, seconds, workers, cpus, walks, gpu, echols, ours):
    directory.mkdir(parents=True)
    n, d, w, target = (case[k] for k in ("n", "d", "w", "target"))
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=gpu, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    states, attempts = [], []
    start = time.monotonic()
    wall_start = time.time()
    deadline = start + seconds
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
        cpu_workers=workers if method == "echols" else 0,
        host_cpus=cpus,
        attempts=attempts,
    )

    def spawn(worker, attempt):
        rng_seed = (seed + worker * 0x9E3779B9 + attempt * 0x85EBCA6B) & 0xFFFFFFFF
        if method == "echols":
            work = directory / f"worker{worker}" / f"attempt{attempt}"
            work.mkdir(parents=True)
            (work / "codes").mkdir()
            command = [str(echols), "--seed", case["path"], "--rng-seed", str(rng_seed)]
            output = work / "codes" / f"{n}_{d}_{w}_{target}.txt"
            affinity = [cpus[worker]]
        else:
            work = directory
            output = work / "raw.positions"
            command = [
                str(ours),
                str(n),
                str(d),
                str(w),
                str(target),
                *METHODS[method],
                "-init",
                case["path"],
                "-keep",
                str(case["initial"]),
                "-seed",
                str(seed),
                "-walks",
                str(walks),
                "-iters",
                "1e12",
                "-restart",
                "20000",
                "-time",
                str(seconds),
                "-o",
                str(output),
            ]
            affinity = cpus
        log = work / "stdout.log"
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

    winner = None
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
                    try:
                        words = certificate(output, case, method == "echols")
                    except (ValueError, OSError) as error:
                        record.update(status="INVALID", reason=str(error))
                        return record
                    if detected <= seconds:
                        winner = words
                        record.update(status="SUCCESS", success_seconds=detected)
                        break
                    # Full output exists but was only observed after the deadline.
                    # The finalizer checks its timestamp after stopping all workers.
                    record["status"] = "TIMEOUT"
                    return record
                if method != "echols":
                    log = Path(state["info"]["log"]).read_text(errors="replace")
                    normal = rc == 1 and re.search(r"RESULT found=0\b", log)
                    record.update(status="NOT_FOUND" if normal else "ERROR", returncode=rc)
                    if not normal:
                        record["reason"] = "solver exited without a verified certificate; inspect stdout.log"
                    return record
                log = Path(state["info"]["log"]).read_text(errors="replace")
                results = re.findall(r"^SBSTResult (.*)$", log, re.M)
                result = json.loads(results[-1]) if results else {}
                if (
                    rc != 0
                    or result.get("success") is not False
                    or result.get("reason") not in ("no_improvement", "no_additional_word")
                ):
                    record.update(
                        status="ERROR",
                        reason="upstream exited abnormally or reported an input/runtime error",
                        returncode=rc,
                    )
                    return record
                terminate(state["process"])
                states[index] = None
                if result.get("reason") == "no_additional_word":
                    continue
                if time.monotonic() < deadline:
                    states[index] = spawn(state["info"]["worker"], state["info"]["attempt"] + 1)
            if winner is not None:
                break
            if all(state is None for state in states):
                record["status"] = "NOT_FOUND"
                break
            time.sleep(max(0, min(0.02, deadline - time.monotonic())))
    finally:
        for state in states:
            if state is not None:
                terminate(state["process"])
                state["info"]["returncode"] = state["process"].returncode
        record["elapsed_seconds"] = time.monotonic() - start
        # A certificate may have been saved just before the deadline, before process exit.
        if winner is None and record["status"] == "TIMEOUT":
            for state in states:
                if state is None or not state["output"].exists():
                    continue
                if state["output"].stat().st_mtime > wall_start + seconds:
                    continue
                try:
                    winner = certificate(state["output"], case, method == "echols")
                except (OSError, ValueError):
                    continue
                record.update(
                    status="SUCCESS",
                    success_seconds=seconds,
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
    return record


def report(out):
    records = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines() if line.strip()]
    grouped = collections.defaultdict(list)
    for row in records:
        grouped[(row["suite"], row["case"], row["method"])].append(row)
    planned = collections.Counter()
    provenance_path = out / "provenance.json"
    if provenance_path.exists():
        provenance = json.loads(provenance_path.read_text())
        suites = {case["id"]: case["suite"] for case in provenance["cases"]}
        for job in provenance["plan"]:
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
            if valid
            else None
        )
        count = planned[(suite, case, method)] or len(rows)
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
                success_rate=len(solved) / len(valid) if valid else None,
                par2_seconds=par2,
                mean_success_seconds=sum(r["success_seconds"] for r in solved) / len(solved)
                if solved
                else None,
            )
        )
    with (out / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]) if table else ["case"])
        writer.writeheader()
        writer.writerows(table)
    lines = [
        "# Benchmark results",
        "",
        f"Recorded trials: {len(records)} / {sum(r['planned'] for r in table)} planned. Pending: {sum(r['pending'] for r in table)}.",
        "",
        "Same input certificate and target; end-to-end wall-clock budget includes seeding, enumeration,",
        "process startup and CPU restarts. Independent validation runs outside the search budget.",
        "CPU core(s) versus GPU + host core(s): system comparison, not an equal-hardware speedup.",
        "",
        "PAR-2 = success time, or 2 × budget for TIMEOUT / NOT_FOUND.",
        "ERROR, INVALID and UNAVAILABLE are excluded from rates and PAR-2 and shown separately.",
        "No statistical significance claim; seeds are repeated measurements within each target.",
        "",
        "| suite | target | method | solved / valid | unavailable | errors | pending | PAR-2 (s) |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in table:
        par2 = "—" if row["par2_seconds"] is None else f"{row['par2_seconds']:.3f}"
        lines.append(
            f"| {row['suite']} | {row['case']} | {row['method']} | {row['successes']}/{row['valid_runs']} | {row['unavailable']} | {row['errors']} | {row['pending']} | {par2} |"
        )
    lines += [
        "",
        "Raw commands, CPU affinity and every attempt are retained in results.jsonl and each trial/result.json.",
        "Machine, binary/source hashes, fixed inputs, plan and upstream revision are retained in provenance.json.",
        "",
    ]
    (out / "REPORT.md").write_text("\n".join(lines))
    return table


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, default=HERE / "manifest.json")
    p.add_argument("--suite", default="known", help="comma-separated suites, or all (excluding smoke)")
    p.add_argument("--cases", help="comma-separated case IDs (overrides --suite)")
    p.add_argument("--methods", default="echols,pt_dcore")
    p.add_argument("--seeds", default="1,2,3,4,5")
    p.add_argument("--seconds", type=float, default=300)
    p.add_argument(
        "--cpu-workers", type=int, default=1, help="CPU SBST workers and cwsa host CPU affinity limit"
    )
    p.add_argument("--walks", type=int, default=2048)
    p.add_argument("--gpu", default="0", help="physical GPU index/UUID assigned through CUDA_VISIBLE_DEVICES")
    p.add_argument("--echols-bin", type=Path, default=ROOT / "third_party/cwc-seeded-tabu-search/bin/sbst")
    p.add_argument("--ours-bin", type=Path, default=ROOT / "bin/cwsa")
    p.add_argument("--out", type=Path)
    p.add_argument("--dry-run", action="store_true", help="save the plan and provenance, execute no solvers")
    p.add_argument("--report", type=Path, help="regenerate report for an existing result directory")
    a = p.parse_args()
    if a.report:
        report(a.report.resolve())
        return
    methods = a.methods.split(",")
    seeds = list(map(int, a.seeds.split(",")))
    allowed_cpus = sorted(os.sched_getaffinity(0))
    if a.seconds <= 0 or not 1 <= a.cpu_workers <= len(allowed_cpus) or a.walks < 32 or a.walks % 32:
        p.error(
            "need positive seconds, 1 <= cpu-workers <= allowed CPUs, and walks a positive multiple of 32"
        )
    if (
        not methods
        or len(set(methods)) != len(methods)
        or any(m not in ["echols", *METHODS] for m in methods)
    ):
        p.error("methods: echols,gpu_tabu,pt,dcore,pt_dcore,lns (no duplicates)")
    if not seeds or len(set(seeds)) != len(seeds) or any(s < 0 or s > 0xFFFFFFFF for s in seeds):
        p.error("seeds must be distinct unsigned 32-bit integers")
    manifest = json.loads(a.manifest.read_text())
    requested = set(a.cases.split(",")) if a.cases else None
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
        minimum = check(words, case["n"], case["d"], case["w"], case["initial"])
        if minimum != case["d"] or case["target"] != case["initial"] + 1:
            p.error("unchanged upstream direct mode needs actual min distance=d and target=initial+1")
        case["path"] = str(path)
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
    cpus = allowed_cpus[: a.cpu_workers]
    availability = {}
    a.echols_bin, a.ours_bin = a.echols_bin.resolve(), a.ours_bin.resolve()
    gpu_info = None
    if any(m != "echols" for m in methods):
        try:
            probe = subprocess.run(
                ["nvidia-smi", "-i", a.gpu, "--query-gpu=name,uuid,driver_version", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            gpu_info = probe.stdout.strip() if probe.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            pass
    for method in methods:
        binary = a.echols_bin if method == "echols" else a.ours_bin
        availability[method] = (
            "binary missing/not executable"
            if not os.access(binary, os.X_OK)
            else "nvidia-smi cannot access the selected GPU"
            if method != "echols" and not gpu_info
            else None
        )
    plan = []
    for case in cases:
        for seed in seeds:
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

    provenance = dict(
        arguments=vars(a),
        cases=cases,
        plan=plan,
        allowed_cpus=allowed_cpus,
        assigned_cpus=cpus,
        gpu_info=gpu_info,
        availability=availability,
        hostname=os.uname().nodename,
        python=sys.version,
        manifest_sha256=sha256(a.manifest),
        upstream_expected=manifest["upstream"],
        upstream_actual=git("rev-parse", "HEAD"),
        upstream_tracked_changes=git("status", "--porcelain", "--untracked-files=no"),
        hashes={
            str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path): sha256(path)
            for path in [a.echols_bin, a.ours_bin, ROOT / "src/cwsa.cu", Path(__file__), HERE / "common.py"]
            if path.exists()
        },
    )
    default_upstream_binary = upstream_path / "bin/sbst"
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
    print(
        f"Output: {out}\nPlan: {len(plan)} trials; upper search budget {len(plan) * a.seconds / 3600:.2f} hours",
        flush=True,
    )
    for method, reason in availability.items():
        if reason:
            print(f"{method}: UNAVAILABLE ({reason})", flush=True)
    if a.dry_run:
        return
    by_id = {c["id"]: c for c in cases}
    with (out / "results.jsonl").open("a") as results:
        for job in plan:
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
                        cpus,
                        a.walks,
                        a.gpu,
                        a.echols_bin,
                        a.ours_bin,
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
            (trial / "result.json").write_text(json.dumps(result, indent=2) + "\n")
            results.write(json.dumps(result) + "\n")
            results.flush()
            print(f"{job['case']} seed={job['seed']} {job['method']}: {result['status']}", flush=True)
    table = report(out)
    print(f"Report: {out / 'REPORT.md'}", flush=True)
    if any(row["errors"] for row in table):
        raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted; all active solver process groups stopped.", file=sys.stderr)
        raise SystemExit(130) from None
