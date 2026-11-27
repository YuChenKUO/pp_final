#!/usr/bin/env python3
"""Select the smallest available authentic code for each of the current 233 parameter groups."""

import argparse
import collections
import concurrent.futures
import csv
import datetime
import io
import json
import re
import shutil
import subprocess
from pathlib import Path

try:
    import code_formats as formats
except ModuleNotFoundError:
    import archive_current_codes as formats

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/datasets"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def write_csv(path, records, keys):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=keys, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
    path.write_text(stream.getvalue())


def verify(out):
    for line in (out / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        if formats.sha((out / name).read_bytes()) != expected:
            raise ValueError(f"package hash mismatch: {name}")
    manifest = json.loads((out / "dataset.json").read_text())
    cases = manifest["cases"]
    reference = json.loads((out / "metadata/current_manifest.json").read_text())["cases"]
    by_param = {(c["n"], c["d"], c["w"]): c for c in reference}
    assert len(cases) == len(by_param) == 233
    assert {(c["n"], c["d"], c["w"]) for c in cases} == set(by_param)
    candidates = json.loads((out / "candidates.json").read_text())
    by_id = {c["candidate_id"]: c for c in candidates}
    jobs = [((out / c["raw"]).read_bytes(), c["n"], c["d"], c["w"], c["initial"]) for c in cases]
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        for c, (minimum, binary) in zip(cases, pool.map(formats.check_job, jobs), strict=True):
            assert binary == (out / c["input"]).read_bytes()
            assert formats.sha(binary) == c["sha256"]
            assert formats.sha((out / c["raw"]).read_bytes()) == c["source_sha256"]
            assert minimum == c["actual_min_distance"] and minimum >= c["d"]
            assert c["target"] == c["initial"] + 1
            key = c["n"], c["d"], c["w"]
            valid = [r for r in candidates if (r["n"], r["d"], r["w"]) == key and r["status"] == "verified"]
            selected = min(valid, key=lambda r: (r["initial"], r["provenance"], r["source_sha256"]))
            assert selected["candidate_id"] == c["selected_candidate"]
            assert by_id[c["selected_candidate"]]["sha256"] == c["sha256"]
            assert c["current_initial"] == by_param[key]["initial"]
            assert c["initial"] <= c["current_initial"]
            assert c["strictly_smaller_than_current"] == (c["initial"] < c["current_initial"])
            assert c["synthetic"] is False
            if c["known_feasible"]:
                assert any(r["initial"] >= c["target"] for r in valid)
    for filename, smaller in (("smaller_codes.json", True), ("same_size_codes.json", False)):
        subset = json.loads((out / filename).read_text())["cases"]
        assert [c["id"] for c in subset] == [
            c["id"] for c in cases if c["strictly_smaller_than_current"] == smaller
        ]
    print(
        "OFFLINE VERIFIED: 233 unique groups, smallest validated candidate selection, raw/code hashes and all pair distances",
        flush=True,
    )


def build(out):
    if out.exists():
        raise SystemExit(f"Refusing to overwrite {out}")
    current_dir = DATA / "current_codes"
    old_dir = DATA / "old_codes_archive"
    for folder in (current_dir, old_dir):
        for line in (folder / "SHA256SUMS").read_text().splitlines():
            expected, name = line.split("  ", 1)
            if formats.sha((folder / name).read_bytes()) != expected:
                raise ValueError(f"source archive changed: {folder / name}")
    current_manifest = json.loads((current_dir / "dataset.json").read_text())
    current = {(c["n"], c["d"], c["w"]): c for c in current_manifest["cases"]}
    assert len(current) == 233
    out.mkdir(parents=True)
    for name in ("codes", "raw", "metadata", "candidate_raw"):
        (out / name).mkdir()
    copies = {
        "metadata/current_manifest.json": current_dir / "dataset.json",
        "metadata/old_manifest.json": old_dir / "dataset.json",
        "metadata/old_table.html": ROOT / "data/table/andw.html",
        "metadata/current_table.html": current_dir / "metadata/Andw.html",
        "metadata/old_records.json": ROOT / "benchmarks/echols/old_records.json",
        "metadata/upstream.json": ROOT / "benchmarks/echols/upstream.json",
    }
    for name, source in copies.items():
        shutil.copyfile(source, out / name)
    records, payloads = [], {}
    dedup = {}

    def add(n, d, w, size, data, provenance, kind, path, minimum=None):
        if (n, d, w) not in current:
            return
        raw_hash = formats.sha(data)
        key = n, d, w, size, raw_hash
        alias = dict(kind=kind, source_path=path, provenance=provenance)
        if key in dedup:
            dedup[key]["aliases"].append(alias)
            return
        cid = f"candidate_{len(records):04d}"
        record = dict(
            candidate_id=cid,
            n=n,
            d=d,
            w=w,
            initial=size,
            provenance=provenance,
            source_kind=kind,
            source_sha256=raw_hash,
            aliases=[alias],
            status="pending",
            candidate_raw=f"candidate_raw/{cid}.txt",
        )
        records.append(record)
        dedup[key] = record
        payloads[cid] = data
        (out / record["candidate_raw"]).write_bytes(data)
        if minimum is not None:
            binary = formats.normalized(formats.parse(data, n), n)
            record.update(
                status="verified",
                actual_min_distance=minimum,
                sha256=formats.sha(binary),
                validation="source_archive_validation_and_hashes",
            )

    for folder, kind in ((old_dir, "historical_archive"), (current_dir, "current_archive")):
        if folder == old_dir:
            source_records = json.loads((folder / "dataset.json").read_text())["cases"]
        else:
            source_records = [
                r for r in json.loads((folder / "files.json").read_text()) if r["status"] == "verified"
            ]
        for r in source_records:
            data = (folder / r["raw"]).read_bytes()
            add(
                r["n"],
                r["d"],
                r["w"],
                r["initial"],
                data,
                r.get("provenance", r.get("url")),
                kind,
                str((folder / r["raw"]).relative_to(ROOT)),
                r["actual_min_distance"],
            )

    for file in sorted((ROOT / "data/seeds/d10").iterdir()):
        match = re.fullmatch(r"a(\d+)\.(\d+)\.(\d+)\.(\d+)H?", file.name)
        if match:
            n, d, w, size = map(int, match.groups())
            add(
                n,
                d,
                w,
                size,
                file.read_bytes(),
                f"https://aeb.win.tue.nl/codes/cwc/d{d}/{file.name}",
                "local_saved_source",
                str(file.relative_to(ROOT)),
            )

    upstream = current_manifest["upstream"]
    repo = ROOT / upstream["path"]
    tree = subprocess.check_output(
        ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", upstream["commit"], "codes"], text=True
    )
    for filename in sorted(tree.splitlines()):
        match = re.fullmatch(r"codes/(\d+)_(\d+)_(\d+)_(\d+)\.txt", filename)
        if not match:
            continue
        n, d, w, size = map(int, match.groups())
        if (n, d, w) not in current:
            continue
        data = subprocess.check_output(["git", "-C", str(repo), "show", f"{upstream['commit']}:{filename}"])
        url = upstream["url"].removesuffix(".git") + f"/blob/{upstream['commit']}/{filename}"
        add(n, d, w, size, data, url, "pinned_echols_certificate", filename)
    license_bytes = subprocess.check_output(["git", "-C", str(repo), "show", f"{upstream['commit']}:LICENSE"])
    (out / "metadata/echols_LICENSE").write_bytes(license_bytes)

    # Recover historical versions outside the first archive's restricted n/w/size range.
    old_links = set(
        re.findall(r"cwc/d(\d+)/a(\d+)\.(\d+)\.(\d+)\.(\d+)(H?)", (ROOT / "data/table/andw.html").read_text())
    )
    urls = {a["provenance"] for r in records for a in r["aliases"]}
    requests = []
    for dd, n, d, w, size, suffix in sorted(old_links):
        n, d, w, size = map(int, (n, d, w, size))
        if int(dd) != d or (n, d, w) not in current:
            continue
        name = f"a{n}.{d}.{w}.{size}{suffix}"
        url = f"https://aeb.win.tue.nl/codes/cwc/d{d}/{name}"
        if url not in urls:
            requests.append((n, d, w, size, name, url))

    def fetch(item):
        n, d, w, size, name, url = item
        try:
            data, status, resolved = formats.request(url)
            return item, data, dict(http_status=status, resolved_url=resolved)
        except Exception as exc:
            return item, None, dict(error=str(exc))

    failures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for item, data, detail in pool.map(fetch, requests):
            n, d, w, size, name, url = item
            if data is None:
                failures.append(dict(filename=name, provenance=url, **detail))
            else:
                add(n, d, w, size, data, url, "historical_snapshot_link", name)
    print(
        f"Collected {len(records)} distinct source candidates; {len(requests)} extra old links checked",
        flush=True,
    )
    pending = [r for r in records if r["status"] == "pending"]
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        jobs = [(payloads[r["candidate_id"]], r["n"], r["d"], r["w"], r["initial"]) for r in pending]
        futures = [pool.submit(formats.check_job, job) for job in jobs]
        for r, future in zip(pending, futures, strict=True):
            try:
                minimum, binary = future.result()
                r.update(
                    status="verified",
                    actual_min_distance=minimum,
                    sha256=formats.sha(binary),
                    validation="full_pairwise_check",
                )
            except Exception as exc:
                r.update(status="unusable_response", error=str(exc))

    cases, index = [], []
    for key, reference in sorted(current.items(), key=lambda item: (item[0][1], item[0][2], item[0][0])):
        valid = [r for r in records if (r["n"], r["d"], r["w"]) == key and r["status"] == "verified"]
        selected = min(valid, key=lambda r: (r["initial"], r["provenance"], r["source_sha256"]))
        n, d, w = key
        stem = f"old233_{n}_{d}_{w}"
        raw = payloads[selected["candidate_id"]]
        binary = formats.normalized(formats.parse(raw, n), n)
        (out / f"raw/{stem}.txt").write_bytes(raw)
        (out / f"codes/{stem}.txt").write_bytes(binary)
        smaller = selected["initial"] < reference["initial"]
        case = dict(
            id=stem,
            suite="old233_d8_d10",
            n=n,
            d=d,
            w=w,
            initial=selected["initial"],
            target=selected["initial"] + 1,
            input=f"codes/{stem}.txt",
            raw=f"raw/{stem}.txt",
            sha256=selected["sha256"],
            source_sha256=selected["source_sha256"],
            provenance=selected["provenance"],
            actual_min_distance=selected["actual_min_distance"],
            echols_distance_compatible=selected["actual_min_distance"] >= d,
            source_kind=selected["source_kind"],
            selected_candidate=selected["candidate_id"],
            selection_rule="minimum initial, then provenance URL, then raw SHA-256",
            current_initial=reference["initial"],
            current_sha256=reference["sha256"],
            gap_to_current=reference["initial"] - selected["initial"],
            strictly_smaller_than_current=smaller,
            known_feasible=True if smaller else None,
            synthetic=False,
            version_status="smaller_available_code" if smaller else "no_smaller_code_found",
        )
        bound = re.search(r"upper bound\s*=\s*(\d+)", raw.decode("utf-8-sig"))
        if bound:
            case.update(
                source_claimed_upper_bound=int(bound[1]),
                target_exceeds_source_claimed_upper_bound=case["target"] > int(bound[1]),
            )
        cases.append(case)
        index.append(dict(case, candidate_count=len(valid)))
    manifest = dict(
        schema=1,
        upstream=upstream,
        created_at_utc=datetime.datetime.now(datetime.UTC).isoformat(),
        note="Same 233 parameter groups as the current archive; smallest available authentic code per group. Mixed historical sources, not a single historical table snapshot; no synthetic deletions.",
        cases=cases,
    )
    write_json(out / "dataset.json", manifest)
    for filename, smaller in (("smaller_codes.json", True), ("same_size_codes.json", False)):
        subset = dict(manifest, cases=[c for c in cases if c["strictly_smaller_than_current"] == smaller])
        write_json(out / filename, subset)
    write_json(out / "code_list.json", index)
    write_json(out / "candidates.json", records)
    write_json(out / "fetch_failures.json", failures)
    write_csv(
        out / "code_list.csv",
        index,
        [
            "id",
            "n",
            "d",
            "w",
            "initial",
            "target",
            "current_initial",
            "gap_to_current",
            "version_status",
            "source_kind",
            "candidate_count",
            "known_feasible",
            "input",
            "sha256",
            "provenance",
        ],
    )
    summary = dict(
        parameter_groups=len(cases),
        strictly_smaller_than_current=sum(c["strictly_smaller_than_current"] for c in cases),
        no_smaller_code_found=sum(not c["strictly_smaller_than_current"] for c in cases),
        candidates=len(records),
        verified_candidates=sum(r["status"] == "verified" for r in records),
        failed_historical_requests=len(failures),
        by_d=dict(collections.Counter(c["d"] for c in cases)),
        selected_source_kinds=dict(collections.Counter(c["source_kind"] for c in cases)),
        targets_above_3750=sum(c["target"] > 3750 for c in cases),
        all_codes_synthetic=False,
    )
    write_json(out / "summary.json", summary)
    shutil.copyfile(__file__, out / "archive_tool.py")
    shutil.copyfile(ROOT / "scripts/archive_current_codes.py", out / "code_formats.py")
    print(json.dumps(summary, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DATA / "old_codes")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify(args.out)
    else:
        build(args.out)


if __name__ == "__main__":
    main()
