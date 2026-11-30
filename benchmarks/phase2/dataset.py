#!/usr/bin/env python3
"""Prepare reproducible Phase 2 inputs from the archived codes and a pinned certificate revision."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ECHOLS = Path(__file__).resolve().parents[1] / "echols"
sys.path.insert(0, str(ECHOLS))
from common import ROOT, check, read_binary, read_positions, sha256, write_positions  # noqa: E402

DATA = ROOT / "data/datasets"
CERTIFICATE_REVISION = "16e6d26a554f57333aab77299d2d6b9df7df0de8"
ARCHIVES = {
    "replay": DATA / "old_codes/phase1_candidates.json",
    "frontier": DATA / "current_codes/dataset.json",
}


def parameters(case):
    return case["n"], case["d"], case["w"]


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def certificate_index():
    best = {}
    paths = git("ls-tree", "-r", "--name-only", CERTIFICATE_REVISION, "results/found").decode()
    for path in paths.splitlines():
        match = re.fullmatch(r"results/found/a(\d+)\.(\d+)\.(\d+)\.(\d+)", path)
        if match:
            n, d, w, size = map(int, match.groups())
            key = n, d, w
            if key not in best or size > best[key][0]:
                best[key] = size, path
    return best


def table_upper_bounds(snapshot):
    bounds = {}
    for cell in re.findall(r"<td\b[^>]*>(.*?)</td>", snapshot, re.S):
        link = re.search(r'href="cwc/d(?:8|10)/a(\d+)\.(\d+)\.(\d+)\.[^"]+">\s*\d+\s*</a>', cell)
        if not link:
            continue
        n, d, w = map(int, link.groups())
        tail = re.sub(r"<sup>.*?</sup>|<[^>]+>", "", cell[link.end() :], flags=re.S).strip()
        # Bare linked values are lower bounds. Several have larger repository certificates.
        if match := re.fullmatch(r"-\s*(\d+)", tail):
            bounds[n, d, w] = int(match[1])
    return bounds


def prepare(out, selected):
    archives = {name: json.loads(path.read_text())["cases"] for name, path in ARCHIVES.items()}
    all_ids = {case["id"] for cases in archives.values() for case in cases}
    if selected - all_ids:
        raise ValueError(f"unknown case IDs: {', '.join(sorted(selected - all_ids))}")
    table = ARCHIVES["frontier"].parent / "metadata/Andw.html"
    bounds = table_upper_bounds(table.read_text())
    best = certificate_index()
    out.mkdir(parents=True)
    (out / "inputs").mkdir()
    cases = []
    for suite, entries in archives.items():
        for archived in entries:
            if selected and archived["id"] not in selected:
                continue
            case = {k: archived[k] for k in ("id", "n", "d", "w", "initial", "target")}
            key = parameters(case)
            upper, bound_origin = None, None
            if suite == "frontier":
                if key in bounds:
                    upper, bound_origin = bounds[key], str(table.relative_to(ROOT))
                elif archived.get("source_claimed_upper_bound") is not None:
                    upper, bound_origin = archived["source_claimed_upper_bound"], archived["provenance"]
            size, certificate = best.get(key, (0, None))
            origin = {"archive": str(ARCHIVES[suite].relative_to(ROOT)), "reference": archived["provenance"]}
            path = out / "inputs" / f"{case['id']}.positions"
            if suite == "frontier" and size > case["initial"]:
                path.write_bytes(git("show", f"{CERTIFICATE_REVISION}:{certificate}"))
                words = read_positions(path, *key)
                check(words, *key, size)
                case.update(initial=size, target=size + 1)
                origin = {"commit": CERTIFICATE_REVISION, "certificate": certificate}
            else:
                archived_path = ARCHIVES[suite].parent / archived["input"]
                if sha256(archived_path) != archived["sha256"]:
                    raise ValueError(f"archive hash mismatch: {archived_path}")
                words = read_binary(archived_path, case["n"])
                write_positions(path, words, *key)
            if upper is not None and case["initial"] > upper:
                raise ValueError(f"{case['id']}: selected certificate exceeds the archived table upper bound")
            case.update(
                suite=suite,
                input=str(path.relative_to(out)),
                sha256=sha256(path),
                origin=origin,
                upper_bound=upper,
                upper_bound_origin=bound_origin,
                exclusion="at_upper_bound" if upper == case["initial"] else None,
                prior_exposure="repository_certificate" if certificate is not None else "unknown",
            )
            cases.append(case)
    manifest = {
        "archives": {name: sha256(path) for name, path in ARCHIVES.items()},
        "table_sha256": sha256(table),
        "certificate_revision": CERTIFICATE_REVISION,
        "cases": cases,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cases", nargs="+", default=[])
    args = parser.parse_args()
    prepare(args.out, set(args.cases))


if __name__ == "__main__":
    main()
