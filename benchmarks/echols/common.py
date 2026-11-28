"""File interchange and independent certificate verification (standard library only)."""

import hashlib
import os
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from verify import check, read_positions  # noqa: E402, F401


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_binary(path, n):
    lines = [line.strip() for line in Path(path).read_text().splitlines() if line.strip()]
    if any(len(line) != n or set(line) - {"0", "1"} for line in lines):
        raise ValueError("bad binary code format")
    return [sum(1 << b for b, ch in enumerate(line) if ch == "1") for line in lines]


def write_binary(path, words, n):
    Path(path).write_text("".join("".join(str(x >> b & 1) for b in range(n)) + "\n" for x in words))


def write_positions(path, words, n, d, w):
    Path(path).write_text(
        f"# n={n} d={d} w={w} M={len(words)}\n"
        + "".join(" ".join(str(b) for b in range(n) if x >> b & 1) + "\n" for x in words)
    )


RESULT_GRACE = 3.0  # seconds for cwsa to report diagnostics after SIGTERM


def published_by(path, wall_deadline):
    """Check for a certificate available at cutoff, before sending any stop signal."""
    try:
        return path.is_file() and path.stat().st_mtime <= wall_deadline
    except OSError:
        return False


def terminate(process, reap_seconds=10.0, grace=0.2):
    """SIGTERM the whole isolated process group, SIGKILL it after `grace` seconds, and reap the
    leader, waiting at most reap_seconds after SIGKILL. Returns False when the leader is still
    alive: a CUDA process stuck in the driver (uninterruptible sleep) ignores SIGKILL, and
    waiting on it would hang the harness."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=reap_seconds)
        except subprocess.TimeoutExpired:
            return False
    # A child could outlive its leader after the leader handled SIGTERM.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    return True
