#!/usr/bin/env python3
"""Freeze a capacity-screened, stratified subset of the frontier candidates."""

import argparse
import csv
import json
import math
import random
from collections import Counter, defaultdict, deque
from pathlib import Path

from dataset import parameters, sha256

MAX_CODE_SIZE = 4000
MAX_CANDIDATE_WORDS = 1 << 23  # Maximum LNS profile entries.


def exposure(logs):
    searched = set()
    for path in logs:
        with path.open() as stream:
            if path.suffix == ".tsv":
                searched.update(
                    tuple(int(row[k]) for k in ("n", "d", "w"))
                    for row in csv.DictReader(stream, delimiter="\t")
                )
            else:
                for row in map(json.loads, stream):
                    key = row["case"].split("_")
                    if len(key) == 4 and key[0] == "old233":
                        searched.add(tuple(map(int, key[1:])))
    return searched


def select(manifest, limit, seed, logs):
    data = json.loads(manifest.read_text())
    searched = exposure(logs)
    groups = defaultdict(list)
    candidates = []
    for case in (c for c in data["cases"] if c["suite"] == "frontier"):
        n, d, w = parameters(case)
        size = case["initial"]
        band = "small" if size < 128 else "medium" if size < 1024 else "large"
        key = d, w, band
        reason = case["exclusion"]
        if not reason and (case["target"] > MAX_CODE_SIZE or math.comb(n, w) > MAX_CANDIDATE_WORDS):
            reason = "capacity_screen"
        if (n, d, w) in searched:
            case["prior_exposure"] = "logged_search"
        record = {
            "id": case["id"],
            "initial": size,
            "stratum": key,
            "exclusion": reason,
            "prior_exposure": case["prior_exposure"],
        }
        candidates.append(record)
        if not reason:
            case["max_code_size"] = MAX_CODE_SIZE
            groups[key].append((case, record))

    rng = random.Random(seed)
    keys = sorted(groups)
    rng.shuffle(keys)
    for group in groups.values():
        rng.shuffle(group)
    queues = deque(deque(groups[key]) for key in keys)
    chosen = []
    while queues and len(chosen) < limit:
        group = queues.popleft()
        case, record = group.popleft()
        chosen.append(case)
        record["selected"] = True
        if group:
            queues.append(group)
    for record in candidates:
        record.setdefault("selected", False)
        if not record["selected"] and record["exclusion"] is None:
            record["exclusion"] = "not_sampled"

    return {
        **data,
        "cases": chosen,
        "candidate_manifest_sha256": sha256(manifest),
        "selection": {
            "seed": seed,
            "limit": limit,
            "max_code_size": MAX_CODE_SIZE,
            "max_candidate_words": MAX_CANDIDATE_WORDS,
            "exposure_logs": {str(path): sha256(path) for path in logs},
            "candidates": candidates,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path, help="new manifest next to the input manifest")
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--exposure-logs", nargs="*", default=[], type=Path)
    args = parser.parse_args()
    if args.limit < 1 or args.manifest.resolve().parent != args.out.resolve().parent:
        parser.error("use a positive limit and put both manifests in the same dataset directory")
    data = select(args.manifest, args.limit, args.seed, args.exposure_logs)
    if not data["cases"]:
        parser.error("no frontier candidates satisfy the capacity screen")
    with args.out.open("x") as stream:
        stream.write(json.dumps(data, indent=2) + "\n")
    counts = Counter(row["exclusion"] for row in data["selection"]["candidates"] if not row["selected"])
    print(f"Selected {len(data['cases'])} frontier cases. Excluded: {dict(counts)}")


if __name__ == "__main__":
    main()
