#!/usr/bin/env python3
"""Archive historical code inputs; verify the finished archive without network access."""

import argparse
import collections
import concurrent.futures
import csv
import datetime
import hashlib
import io
import json
import re
import shutil
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://aeb.win.tue.nl/codes/"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse(data, n):
    lines = [
        line.strip()
        for line in data.decode().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if lines and lines[0] == "$BASE=16":
        if len(lines) > 1 and lines[1].startswith("$N="):
            packed_n = int(lines[1][3:])
            if packed_n != n:
                raise ValueError("packed length differs from filename")
            width = (n + 3) // 4
            stream = "".join(lines[2:])
            if len(stream) % width:
                raise ValueError("incomplete packed hexadecimal word")
            return [int(stream[i : i + width], 16) for i in range(0, len(stream), width)]
        return [int(line, 16) for line in lines[1:]]
    if lines and all(len(line) == n and set(line) <= {"0", "1"} for line in lines):
        return [sum((ch == "1") << i for i, ch in enumerate(line)) for line in lines]
    raise ValueError("unsupported source format")


def validate(words, n, d, w, size):
    if len(words) != size or len(set(words)) != size:
        raise ValueError("wrong size or duplicate codewords")
    if any(x < 0 or x >= 1 << n or x.bit_count() != w for x in words):
        raise ValueError("wrong length or weight")
    minimum = min(((x ^ y).bit_count() for i, x in enumerate(words) for y in words[i + 1 :]), default=n)
    if minimum < d:
        raise ValueError(f"minimum distance {minimum} < {d}")
    return minimum


def binary(words, n):
    return "".join("".join(str(x >> i & 1) for i in range(n)) + "\n" for x in words).encode()


def verify(out):
    sums = out / "SHA256SUMS"
    if sums.exists():
        for line in sums.read_text().splitlines():
            expected, name = line.split("  ", 1)
            if digest((out / name).read_bytes()) != expected:
                raise ValueError(f"package hash mismatch: {name}")
    manifest = json.loads((out / "dataset.json").read_text())
    for name, expected in manifest["archive_files_sha256"].items():
        if digest((out / name).read_bytes()) != expected:
            raise ValueError(f"archive hash mismatch: {name}")
    for case in manifest["cases"]:
        data = (out / case["input"]).read_bytes()
        if digest(data) != case["sha256"]:
            raise ValueError(f"input hash mismatch: {case['id']}")
        minimum = validate(parse(data, case["n"]), case["n"], case["d"], case["w"], case["initial"])
        if minimum != case["actual_min_distance"]:
            raise ValueError(f"minimum distance mismatch: {case['id']}")
        if case["target"] != case["initial"] + 1:
            raise ValueError(f"target mismatch: {case['id']}")
        if case.get("raw"):
            raw = (out / case["raw"]).read_bytes()
            if digest(raw) != case["source_sha256"]:
                raise ValueError(f"raw hash mismatch: {case['id']}")
            if binary(parse(raw, case["n"]), case["n"]) != data:
                raise ValueError(f"raw/input mismatch: {case['id']}")
    print(
        f"OFFLINE VERIFIED: {len(manifest['cases'])} codes, hashes, sizes, weights, distinctness, all pair distances"
    )


def build(out):
    if out.exists():
        raise SystemExit(f"Refusing to overwrite {out}")
    pins = json.loads((ROOT / "benchmarks/echols/old_records.json").read_text())
    pinned = {entry["file"]: entry for entry in pins["entries"]}
    snapshot = (ROOT / "data/table/andw.html").read_bytes()
    candidates = {}
    pattern = r"cwc/d(\d+)/a(\d+)\.(\d+)\.(\d+)\.(\d+)(H?)"
    for dist, n, d, w, size, suffix in re.findall(pattern, snapshot.decode()):
        n, d, w, size = map(int, (n, d, w, size))
        if int(dist) != d or d not in (8, 10) or w not in (6, 7, 8) or n > 63 or size + 1 > 3750:
            continue
        name = f"a{n}.{d}.{w}.{size}{suffix}"
        candidates[name] = dict(
            n=n, d=d, w=w, record=size, url=BASE + f"cwc/d{d}/{name}", groups=["snapshot_scope"]
        )
    for name, entry in pinned.items():
        groups = candidates.get(name, {}).get("groups", []) + ["historical_41"]
        candidates[name] = dict(entry, groups=groups)
    out.mkdir(parents=True)
    for name in ("raw", "codes", "metadata"):
        (out / name).mkdir()
    shutil.copyfile(ROOT / "data/table/andw.html", out / "metadata/andw.html")
    shutil.copyfile(ROOT / "benchmarks/echols/old_records.json", out / "metadata/old_records.json")
    shutil.copyfile(ROOT / "benchmarks/echols/upstream.json", out / "metadata/upstream.json")
    upstream = json.loads((out / "metadata/upstream.json").read_text())
    old_manifest = json.loads((ROOT / "benchmarks/echols/manifest.json").read_text())
    normalized = {
        (c["n"], c["d"], c["w"], c["initial"]): c
        for c in old_manifest["cases"]
        if c["suite"] in ("setA", "pilot")
    }
    now = datetime.datetime.now(datetime.UTC).isoformat()

    def obtain(item):
        name, entry = item
        n, d, w, size = (entry[k] for k in ("n", "d", "w", "record"))
        record = dict(
            filename=name,
            n=n,
            d=d,
            w=w,
            initial=size,
            target=size + 1,
            url=entry["url"],
            groups=entry["groups"],
            checked_at_utc=now,
        )
        if name in pinned:
            record.update(
                historical_selection=entry["set"],
                excluded_because=entry.get("excluded_because"),
                expected_original_sha256=entry["sha256"],
                prior_improvement_known=True,
            )
        else:
            record["prior_improvement_known"] = None
        raw = None
        downloaded = None
        # Check the actual historical endpoint even when a local copy exists.
        try:
            request = urllib.request.Request(
                entry["url"], headers={"User-Agent": "cw-historical-code-archive/1"}
            )
            with urllib.request.urlopen(request, timeout=20) as response:
                downloaded = response.read()
                record.update(http_status=response.status, resolved_url=response.url)
            record["online_sha256"] = digest(downloaded)
            if name in pinned and digest(downloaded) != entry["sha256"]:
                raise ValueError("online bytes differ from pinned historical SHA-256")
            words = parse(downloaded, n)
            minimum = validate(words, n, d, w, size)
            raw = downloaded
            record["online_status"] = "available_verified"
            record["recovered_from"] = "historical_url"
        except Exception as exc:
            record.update(
                online_status="downloaded_without_usable_code"
                if downloaded is not None
                else "request_failed",
                online_error=str(exc),
            )
            if downloaded is not None:
                (out / "metadata" / ("endpoint_response_" + name)).write_bytes(downloaded)
            words = None
            for local in [ROOT / "data/seeds/brouwer_old" / name, ROOT / f"data/seeds/d{d}" / name]:
                if local.is_file():
                    data = local.read_bytes()
                    if name in pinned and digest(data) != entry["sha256"]:
                        continue
                    try:
                        candidate = parse(data, n)
                        minimum = validate(candidate, n, d, w, size)
                    except ValueError:
                        continue
                    words, raw = candidate, data
                    record["recovered_from"] = str(local.relative_to(ROOT))
                    break
            if words is None and name in pinned and (n, d, w, size) in normalized:
                original = normalized[n, d, w, size]
                local = ROOT / "benchmarks/echols" / original["input"]
                data = local.read_bytes()
                if digest(data) != original["sha256"]:
                    raise ValueError(f"local normalized hash mismatch: {local}") from exc
                words = parse(data, n)
                minimum = validate(words, n, d, w, size)
                record["recovered_from"] = str(local.relative_to(ROOT))
            if words is None:
                record["status"] = "missing"
                return record, None
        normalized_bytes = binary(words, n)
        stem = name.removeprefix("a").replace(".", "_")
        case = dict(
            id="old_" + stem,
            suite="old_archive",
            n=n,
            d=d,
            w=w,
            initial=size,
            target=size + 1,
            input=f"codes/{name}.txt",
            sha256=digest(normalized_bytes),
            actual_min_distance=minimum,
            provenance=entry["url"],
            groups=entry["groups"],
            known_feasible=True if name in pinned else None,
            historical_selection=entry.get("set"),
            raw=None,
            echols_distance_compatible=minimum == d,
        )
        bound = re.search(r"upper bound\s*=\s*(\d+)", raw.decode() if raw is not None else "")
        if bound:
            case["source_claimed_upper_bound"] = int(bound[1])
            case["target_exceeds_source_claimed_upper_bound"] = size + 1 > int(bound[1])
        (out / case["input"]).write_bytes(normalized_bytes)
        if raw is not None:
            case.update(raw=f"raw/{name}", source_sha256=digest(raw))
            (out / case["raw"]).write_bytes(raw)
        record.update(
            status="verified", input=case["input"], sha256=case["sha256"], actual_min_distance=minimum
        )
        return record, case

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(obtain, sorted(candidates.items())))
    catalog = [r for r, _ in results]
    cases = [c for _, c in results if c is not None]
    metadata_files = sorted(p for p in (out / "metadata").rglob("*") if p.is_file())
    manifest = dict(
        schema=1,
        created_at_utc=now,
        upstream=upstream,
        note="Historical input archive, not a held-out benchmark. No split or outcome-based filtering. See README.md.",
        archive_files_sha256={str(p.relative_to(out)): digest(p.read_bytes()) for p in metadata_files},
        cases=cases,
    )
    (out / "dataset.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    (out / "catalog.json").write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "n",
            "d",
            "w",
            "initial",
            "target",
            "groups",
            "historical_selection",
            "actual_min_distance",
            "input",
            "sha256",
        ]
    )
    for c in cases:
        writer.writerow(
            [
                c[k] if k != "groups" else ";".join(c[k])
                for k in [
                    "id",
                    "n",
                    "d",
                    "w",
                    "initial",
                    "target",
                    "groups",
                    "historical_selection",
                    "actual_min_distance",
                    "input",
                    "sha256",
                ]
            ]
        )
    (out / "code_list.csv").write_text(buf.getvalue())
    summary = dict(
        candidates=len(catalog),
        verified=len(cases),
        missing=sum(r["status"] == "missing" for r in catalog),
        online=dict(collections.Counter(r["online_status"] for r in catalog)),
        groups={g: sum(g in c["groups"] for c in cases) for g in ("historical_41", "snapshot_scope")},
        by_distance=dict(sorted(collections.Counter(c["d"] for c in cases).items())),
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data/datasets/old_codes_archive")
    parser.add_argument(
        "--verify", action="store_true", help="offline only; never fetch or change code inputs"
    )
    args = parser.parse_args()
    if args.verify:
        verify(args.out)
    else:
        build(args.out)


if __name__ == "__main__":
    main()
