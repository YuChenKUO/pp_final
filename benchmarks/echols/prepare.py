#!/usr/bin/env python3
"""Fetch/build pinned upstream, build cwsa, and freeze identical input certificates.

Usage: python3 benchmarks/echols/prepare.py [--skip-gpu-build] [--prepare-only]

Suites: smoke, recovery, known, frontier (from the Echols repository and our results), and the
proposal's sets built from old_records.json: setA (28 known-feasible targets, L+1 from the record
code that stood before our improvement) and pilot (the 4 pilot targets, for tuning -walks).
Missing old record codes are downloaded from Brouwer's table into data/seeds/brouwer_old/ and
must match the SHA-256 pinned in old_records.json.
"""

import argparse
import hashlib
import json
import random
import subprocess
import urllib.request
from pathlib import Path

from common import ROOT, check, read_binary, read_positions, sha256, write_binary

HERE = Path(__file__).resolve().parent


def old_record(entry):
    """Words of a pinned old record code, downloading it into data/seeds/brouwer_old/ if missing."""
    path = ROOT / "data/seeds/brouwer_old" / entry["file"]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(entry["url"], headers={"User-Agent": "cw-benchmark-prepare"})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise SystemExit(f"{entry['url']} changed since it was pinned in old_records.json; not used.")
        path.write_bytes(data)
    if sha256(path) != entry["sha256"]:
        raise SystemExit(f"{path} does not match the SHA-256 pinned in old_records.json.")
    lines = [line.strip() for line in path.read_text().splitlines() if line.strip()]
    if lines[0] != "$BASE=16":
        raise ValueError(f"{path}: expected Brouwer's $BASE=16 format")
    return [int(x, 16) for x in lines[1:]]  # bit k of the number is coordinate k


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--skip-gpu-build", action="store_true")
    p.add_argument("--prepare-only", action="store_true", help="do not build either binary")
    a = p.parse_args()
    upstream = json.loads((HERE / "upstream.json").read_text())
    repo = ROOT / upstream["path"]
    if not repo.exists():
        subprocess.run(["git", "clone", upstream["url"], str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "checkout", "--detach", upstream["commit"]], check=True)
    head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    if head != upstream["commit"]:
        raise SystemExit(f"Upstream checkout must be {upstream['commit']}; found {head}. No files changed.")
    if subprocess.check_output(
        ["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=no"], text=True
    ).strip():
        raise SystemExit("Upstream tracked files are modified; use a clean pinned checkout.")
    if not a.prepare_only:
        subprocess.run(["make", "-C", str(repo)], check=True)
        if not a.skip_gpu_build:
            subprocess.run(["make", "-C", str(ROOT)], check=True)
    data = HERE / "data"
    data.mkdir(exist_ok=True)
    cases = []

    def save(case_id, suite, n, d, w, words, target, provenance, **extra):
        minimum = check(words, n, d, w)
        if minimum != d:
            raise ValueError(
                f"{case_id}: actual min distance {minimum} differs from d={d}; upstream infers d"
            )
        path = data / (case_id + ".txt")
        write_binary(path, words, n)
        cases.append(
            dict(
                id=case_id,
                suite=suite,
                n=n,
                d=d,
                w=w,
                target=target,
                initial=len(words),
                input=str(path.relative_to(HERE)),
                sha256=sha256(path),
                provenance=provenance,
                **extra,
            )
        )

    save(
        "smoke_6_4_3",
        "smoke",
        6,
        4,
        3,
        [7, 25, 42],
        4,
        "Small calibration, known optimum M=4",
        known_feasible=True,
    )
    # Source certificates are supplied by the paper, not by our own successful runs.
    for name in ["21_6_5_109", "28_8_6_132", "29_8_7_351", "30_8_7_404", "33_8_7_557", "49_10_8_1035"]:
        n, d, w, m = map(int, name.split("_"))
        source = repo / "codes" / (name + ".txt")
        words = read_binary(source, n)
        check(words, n, d, w, m)
        rng = random.Random(20261119 + n * 100 + d * 10 + w)
        index = rng.randrange(m)
        save(
            "recovery_" + name,
            "recovery",
            n,
            d,
            w,
            words[:index] + words[index + 1 :],
            m,
            f"{upstream['url']}@{head}:codes/{name}.txt",
            source_sha256=sha256(source),
            removed_index=index,
            known_feasible=True,
        )
    # Intact published certificates -> larger, independently known feasible targets.
    # Unlike recovery, these are not constructed by deleting an easily reinserted word.
    for name in [
        "27_8_8_775",
        "29_8_7_351",
        "30_8_7_404",
        "31_8_7_475",
        "33_8_7_557",
        "31_8_8_1352",
        "38_8_6_303",
        "40_8_7_1230",
    ]:
        n, d, w, m = map(int, name.split("_"))
        source = repo / "codes" / (name + ".txt")
        witness = ROOT / "results/found" / f"a{n}.{d}.{w}.{m + 1}"
        check(read_positions(witness, n, d, w), n, d, w, m + 1)
        words = read_binary(source, n)
        check(words, n, d, w, m)
        save(
            "known_" + name,
            "known",
            n,
            d,
            w,
            words,
            m + 1,
            f"{upstream['url']}@{head}:codes/{name}.txt",
            source_sha256=sha256(source),
            known_feasible=True,
            witness=str(witness.relative_to(ROOT)),
            witness_sha256=sha256(witness),
        )
    for name in [
        "a27.8.8.776",
        "a29.8.7.352",
        "a30.8.7.406",
        "a31.8.7.478",
        "a33.8.7.559",
        "a34.8.7.604",
        "a38.8.6.305",
        "a40.8.6.346",
    ]:
        n, d, w, m = map(int, name[1:].split("."))
        source = ROOT / "results/found" / name
        words = read_positions(source, n, d, w)
        check(words, n, d, w, m)
        save(
            "frontier_" + name[1:].replace(".", "_"),
            "frontier",
            n,
            d,
            w,
            words,
            m + 1,
            f"results/found/{name}",
            source_sha256=sha256(source),
            known_feasible=False,
        )
    # Proposal sec. 5: start from the record code that stood before our improvement, target L+1.
    for entry in json.loads((HERE / "old_records.json").read_text())["entries"]:
        if entry["set"] not in ("setA", "pilot"):
            continue
        n, d, w, record = entry["n"], entry["d"], entry["w"], entry["record"]
        words = old_record(entry)
        check(words, n, d, w, record)
        witness = ROOT / entry["witness"]
        check(read_positions(witness, n, d, w), n, d, w, record + 1)
        save(
            f"{entry['set']}_{n}_{d}_{w}_{record}",
            entry["set"],
            n,
            d,
            w,
            words,
            record + 1,
            entry["url"],
            source_sha256=entry["sha256"],
            known_feasible=True,
            witness=entry["witness"],
            witness_sha256=sha256(witness),
        )
    config = dict(
        schema=1,
        upstream=upstream,
        note="Recovery is selected and biased, frontier means local best as of preparation, not a current world-record claim. "
        "setA and pilot are entries we improved before, so they are biased toward our method.",
        cases=cases,
    )
    path = HERE / "manifest.json"
    path.write_text(json.dumps(config, indent=2) + "\n")
    print(f"Prepared {len(cases)} cases in {path}")


if __name__ == "__main__":
    main()
