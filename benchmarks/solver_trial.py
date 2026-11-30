"""Run a CUDA extension attempt and validate its own certificate."""

import re
import subprocess
import time

from phase2.dataset import check, parameters, read_positions, sha256

METHODS = {
    "pt": ["-pt", "0.3", "3.0", "-dcore", "10"],
    "tabu": ["-tabu", "-dcore", "10"],
    "lns": ["-lns", "6"],
    "completion": ["-complete"],
}


def run_trial(
    case, method, seed, start, target, seconds, directory, solver, env, *, elite=None, deadline=None
):
    directory.mkdir()
    certificate = directory / "code.positions"
    command = [
        str(solver),
        *map(str, parameters(case)),
        str(target),
        *METHODS[method],
        "-init",
        str(start),
        "-time",
        str(seconds),
        "-seed",
        str(seed),
        "-o",
        str(certificate),
    ]
    if method in ("pt", "tabu"):
        command.extend(["-walks", "2048", "-keep", str(target - 1)])
        if elite is not None:
            command.extend(["-elite", str(elite)])
    before = time.monotonic()
    before_wall = time.time()
    timeout = seconds + 30 if deadline is None else max(0, deadline - before)
    try:
        result = subprocess.run(
            command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout
        )
        output, returncode = result.stdout, result.returncode
    except subprocess.TimeoutExpired as error:
        output, returncode = (error.stdout or b"").decode(errors="replace"), None
        if deadline is None:
            (directory / "solver.log").write_text(output)
            raise
    elapsed = time.monotonic() - before
    log = directory / "solver.log"
    log.write_text(output)
    outcome = re.search(r"^RESULT found=([01])\b", output, re.M)
    if returncode is not None and (outcome is None or returncode != int(outcome[1] == "0")):
        raise RuntimeError(f"unexpected solver exit {returncode}; see {log}")
    published_before_deadline = (
        returncode is None
        and deadline is not None
        and certificate.is_file()
        and certificate.stat().st_mtime <= before_wall + timeout
    )
    success = returncode == 0 or published_before_deadline
    component = None
    pool = re.search(r"^complete: backbone \d+, need \d+, pool (\d+),", output, re.M)
    enumeration_failure = re.search(r"^complete: pool enumeration unavailable: (.+)$", output, re.M)
    if success:
        words = read_positions(certificate, *parameters(case))
        check(words, *parameters(case), size=target)
        completion = re.search(r"CODE COMPLETED by (\w+)", output)
        component = "dcore" if "completed by difference core" in output else "walk"
        if method == "lns":
            component = "lns_repair"
        if completion:
            component = completion[1]
        elif returncode is None and outcome is None:
            component = "unreported"
    return dict(
        method=method,
        seed=seed,
        target=target,
        budget_seconds=seconds,
        elapsed_seconds=elapsed,
        success=success,
        deadline_reached=returncode is None,
        certificate=str(certificate) if success else None,
        certificate_sha256=sha256(certificate) if success else None,
        component=component,
        candidate_pool_size=int(pool[1]) if pool else None,
        enumeration_failure=enumeration_failure[1] if enumeration_failure else None,
        command=command,
        log=str(log),
    )
