#!/usr/bin/env python3
"""Freeze all linked d=8/10 codes from a live Brouwer table snapshot."""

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
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLE = "https://aeb.win.tue.nl/codes/Andw.html"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def parse(data, n):
    text = data.decode("utf-8-sig")
    lines = [x.strip() for x in text.splitlines() if x.strip() and not x.lstrip().startswith("#")]
    if lines and lines[0] == "$EXEC orbit":
        # Interpret the permutation as data; never execute the source directive.
        delimiter = lines.index("..")
        generators = []
        for line in lines[1:delimiter]:
            generator = list(map(int, line.split(",")))
            if len(generator) > n or set(generator) != set(range(len(generator))):
                raise ValueError("unsupported orbit permutation")
            permutation = list(range(n))
            for i, image in enumerate(generator):
                permutation[n - 1 - i] = n - 1 - image
            generators.append(permutation)
        seeds = parse(("\n".join(lines[delimiter + 1 :]) + "\n").encode(), n)
        words, todo = set(seeds), list(seeds)
        while todo:
            x = todo.pop()
            for permutation in generators:
                y = sum(1 << permutation[i] for i in range(n) if x >> i & 1)
                if y not in words:
                    words.add(y)
                    todo.append(y)
        return sorted(words)
    if lines and lines[0] == "$BASE=16":
        if len(lines) > 1 and lines[1].startswith("$N="):
            if int(lines[1][3:]) != n:
                raise ValueError("packed length mismatch")
            width = (n + 3) // 4
            stream = "".join(lines[2:])
            if len(stream) % width:
                raise ValueError("incomplete packed word")
            return [int(stream[i : i + width], 16) for i in range(0, len(stream), width)]
        return [int(line, 16) for line in lines[1:]]
    if lines and all(len(x) == n and not set(x) - {"0", "1"} for x in lines):
        return [sum((c == "1") << i for i, c in enumerate(x)) for x in lines]
    raise ValueError("response has no recognized codeword list")


def normalized(words, n):
    return "".join("".join(str(x >> i & 1) for i in range(n)) + "\n" for x in words).encode()


def check_job(job):
    data, n, d, w, size = job
    words = parse(data, n)
    if len(words) != size or len(set(words)) != size:
        raise ValueError("wrong code size or duplicates")
    if any(x < 0 or x >= 1 << n or x.bit_count() != w for x in words):
        raise ValueError("wrong length or weight")
    minimum = n
    for i, x in enumerate(words):
        for y in words[i + 1 :]:
            distance = (x ^ y).bit_count()
            if distance < d:
                raise ValueError(f"invalid pair distance {distance} < {d}")
            minimum = min(minimum, distance)
    return minimum, normalized(words, n)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def write_csv(path, rows, keys):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=keys, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    path.write_text(buf.getvalue())


def request(url):
    error = None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "cw-current-code-archive/1"})
            with urllib.request.urlopen(req, timeout=25) as response:
                return response.read(), response.status, response.url
        except Exception as exc:
            error = exc
    raise error


def verify(out):
    for line in (out / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        if sha((out / name).read_bytes()) != expected:
            raise ValueError(f"hash mismatch: {name}")
    records = json.loads((out / "files.json").read_text())
    valid = [r for r in records if r["status"] == "verified"]
    jobs = [((out / r["raw"]).read_bytes(), r["n"], r["d"], r["w"], r["initial"]) for r in valid]
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        for record, (minimum, binary) in zip(valid, pool.map(check_job, jobs), strict=True):
            if binary != (out / record["input"]).read_bytes() or minimum != record["actual_min_distance"]:
                raise ValueError(f"normalization mismatch: {record['filename']}")
            if (
                sha(binary) != record["sha256"]
                or sha((out / record["raw"]).read_bytes()) != record["source_sha256"]
            ):
                raise ValueError(f"record hash mismatch: {record['filename']}")
    index = json.loads((out / "code_list.json").read_text())
    manifest = json.loads((out / "dataset.json").read_text())
    by_file = {r["filename"]: r for r in records}
    assert len(index) == len({(r["n"], r["d"], r["w"]) for r in index})
    assert len(index) == 233 and sum(r.get("table_linked", True) for r in records) == 238
    assert len(manifest["cases"]) == sum(r["selected_file"] is not None for r in index)
    for row in index:
        candidates = [
            r
            for r in records
            if (r["n"], r["d"], r["w"]) == (row["n"], row["d"], row["w"]) and r["status"] == "verified"
        ]
        if candidates:
            selected = sorted(candidates, key=lambda r: (-r["initial"], r["url"]))[0]
            assert row["selected_file"] == selected["filename"]
        else:
            assert row["selected_file"] is None
    for c in manifest["cases"]:
        r = by_file[c["source_filename"]]
        assert r["status"] == "verified" and c["sha256"] == r["sha256"]
        assert c["target"] == c["initial"] + 1
    print(
        f"OFFLINE VERIFIED: {len(index)} parameter groups, {len(valid)} valid files, {len(manifest['cases'])} primary inputs",
        flush=True,
    )


def build(out):
    if out.exists():
        raise SystemExit(f"Refusing to overwrite {out}")
    snapshot, status, resolved = request(TABLE)
    links = re.findall(r"""href\s*=\s*["']([^"']+)["']""", snapshot.decode(), re.I)
    sources = {}
    for link in links:
        m = re.fullmatch(r"cwc/d(8|10)/a(\d+)\.(8|10)\.(\d+)\.(\d+)([^/?#]*)", link)
        if not m or m[1] != m[3]:
            continue
        filename = Path(link).name
        sources[link] = dict(
            filename=filename,
            n=int(m[2]),
            d=int(m[3]),
            w=int(m[4]),
            initial=int(m[5]),
            url=urllib.parse.urljoin(TABLE, link),
        )
    groups = {(r["n"], r["d"], r["w"]) for r in sources.values()}
    if len(groups) != 233 or len(sources) != 238:
        raise SystemExit(
            f"Table changed: {len(groups)} groups / {len(sources)} files; expected 233 / 238. No dataset created."
        )
    out.mkdir(parents=True)
    for name in ("raw", "codes", "metadata"):
        (out / name).mkdir()
    (out / "metadata/Andw.html").write_bytes(snapshot)
    write_json(
        out / "metadata/source.json",
        dict(
            url=TABLE,
            resolved_url=resolved,
            http_status=status,
            fetched_at_utc=datetime.datetime.now(datetime.UTC).isoformat(),
            sha256=sha(snapshot),
            selection="All distinct directly linked cwc/d8/a... or cwc/d10/a... files; no n, w, size, outcome filters.",
        ),
    )
    shutil.copyfile(ROOT / "benchmarks/echols/upstream.json", out / "metadata/upstream.json")

    def fetch(record):
        record = record.copy()
        try:
            data, status, resolved = request(record["url"])
            record.update(
                raw="raw/" + record["filename"],
                source_sha256=sha(data),
                http_status=status,
                resolved_url=resolved,
                status="downloaded",
            )
            (out / record["raw"]).write_bytes(data)
        except Exception as exc:
            record.update(status="download_failed", error=str(exc))
        return record

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records = list(
            pool.map(
                fetch,
                sorted(sources.values(), key=lambda r: (r["d"], r["w"], r["n"], r["initial"], r["url"])),
            )
        )
    print(
        f"Downloaded {sum(r['status'] == 'downloaded' for r in records)}/{len(records)} source responses",
        flush=True,
    )
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        pending = []
        for r in records:
            if r["status"] == "downloaded":
                data = (out / r["raw"]).read_bytes()
                pending.append((r, pool.submit(check_job, (data, r["n"], r["d"], r["w"], r["initial"]))))
        for r, future in pending:
            try:
                minimum, binary = future.result()
                r.update(
                    status="verified",
                    actual_min_distance=minimum,
                    input="codes/" + r["filename"] + ".txt",
                    sha256=sha(binary),
                    echols_distance_compatible=minimum >= r["d"],
                )
                (out / r["input"]).write_bytes(binary)
                bound = re.search(r"upper bound\s*=\s*(\d+)", (out / r["raw"]).read_text())
                if bound:
                    r.update(
                        source_claimed_upper_bound=int(bound[1]),
                        target_exceeds_source_claimed_upper_bound=r["initial"] + 1 > int(bound[1]),
                    )
            except Exception as exc:
                r.update(status="unusable_response", error=str(exc))
    repair_records(out, records)
    finalize(out, records)


def repair_records(out, records):
    """Recover supported source formats and explicitly label alternate certificates."""
    for r in records:
        if r["status"] == "verified" or not r.get("raw"):
            continue
        try:
            minimum, binary = check_job(((out / r["raw"]).read_bytes(), r["n"], r["d"], r["w"], r["initial"]))
        except ValueError:
            continue
        r.update(
            status="verified",
            actual_min_distance=minimum,
            input="codes/" + r["filename"] + ".txt",
            sha256=sha(binary),
            echols_distance_compatible=minimum >= r["d"],
        )
        r.pop("error", None)
        (out / r["input"]).write_bytes(binary)
    upstream = json.loads((out / "metadata/upstream.json").read_text())
    groups = {(r["n"], r["d"], r["w"]) for r in records}
    for n, d, w in sorted(groups):
        linked = [r for r in records if (r["n"], r["d"], r["w"]) == (n, d, w)]
        if any(r["status"] == "verified" for r in linked):
            continue
        size = max(r["initial"] for r in linked)
        source = f"codes/{n}_{d}_{w}_{size}.txt"
        result = subprocess.run(
            ["git", "-C", str(ROOT / upstream["path"]), "show", f"{upstream['commit']}:{source}"],
            capture_output=True,
        )
        if result.returncode:
            continue
        minimum, binary = check_job((result.stdout, n, d, w, size))
        filename = "echols_" + Path(source).name
        record = dict(
            filename=filename,
            n=n,
            d=d,
            w=w,
            initial=size,
            table_linked=False,
            source_kind="pinned_echols_alternate_certificate",
            replaces_missing_code_from=[r["filename"] for r in linked],
            url=upstream["url"].removesuffix(".git") + f"/blob/{upstream['commit']}/{source}",
            raw="raw/" + filename,
            source_sha256=sha(result.stdout),
            status="verified",
            input="codes/" + filename,
            sha256=sha(binary),
            actual_min_distance=minimum,
            echols_distance_compatible=minimum >= d,
        )
        (out / record["raw"]).write_bytes(result.stdout)
        (out / record["input"]).write_bytes(binary)
        records.append(record)
        license_data = subprocess.run(
            ["git", "-C", str(ROOT / upstream["path"]), "show", f"{upstream['commit']}:LICENSE"],
            capture_output=True,
            check=True,
        ).stdout
        (out / "metadata/echols_LICENSE").write_bytes(license_data)


def finalize(out, records):
    groups = {(r["n"], r["d"], r["w"]) for r in records if r.get("table_linked", True)}
    index, cases = [], []
    for n, d, w in sorted(groups, key=lambda k: (k[1], k[2], k[0])):
        linked = [r for r in records if (r["n"], r["d"], r["w"]) == (n, d, w)]
        usable = sorted(
            (r for r in linked if r["status"] == "verified"), key=lambda r: (-r["initial"], r["url"])
        )
        row = dict(
            id=f"current_{n}_{d}_{w}",
            n=n,
            d=d,
            w=w,
            linked_files=[r["filename"] for r in linked if r.get("table_linked", True)],
            status="verified" if usable else "missing_code",
            selected_file=usable[0]["filename"] if usable else None,
        )
        if usable:
            r = usable[0]
            row.update(initial=r["initial"], target=r["initial"] + 1, input=r["input"], sha256=r["sha256"])
            row["source_kind"] = r.get("source_kind", "table_link")
            case = {
                k: r[k]
                for k in (
                    "n",
                    "d",
                    "w",
                    "initial",
                    "input",
                    "sha256",
                    "actual_min_distance",
                    "source_sha256",
                    "echols_distance_compatible",
                )
            }
            case.update(
                id=row["id"],
                suite="current_d8_d10",
                target=r["initial"] + 1,
                provenance=r["url"],
                source_filename=r["filename"],
                known_feasible=None,
                source_kind=r.get("source_kind", "table_link"),
            )
            for k in ("source_claimed_upper_bound", "target_exceeds_source_claimed_upper_bound"):
                if k in r:
                    case[k] = r[k]
            cases.append(case)
        index.append(row)
    write_json(out / "files.json", records)
    write_json(out / "code_list.json", index)
    write_csv(
        out / "code_list.csv",
        index,
        [
            "id",
            "n",
            "d",
            "w",
            "status",
            "source_kind",
            "selected_file",
            "initial",
            "target",
            "input",
            "sha256",
        ],
    )
    write_csv(
        out / "files.csv",
        records,
        [
            "filename",
            "n",
            "d",
            "w",
            "initial",
            "status",
            "source_kind",
            "table_linked",
            "actual_min_distance",
            "url",
            "raw",
            "input",
            "source_sha256",
            "sha256",
            "error",
        ],
    )
    manifest = dict(
        schema=1,
        upstream=json.loads((out / "metadata/upstream.json").read_text()),
        note="Current table archive. Largest validated linked code per parameter group; not an old-code dataset or a benchmark split.",
        cases=cases,
    )
    write_json(out / "dataset.json", manifest)
    summary = dict(
        parameter_groups=len(index),
        linked_files=sum(r.get("table_linked", True) for r in records),
        archived_source_files=len(records),
        usable_parameter_groups=len(cases),
        verified_files=sum(r["status"] == "verified" for r in records),
        file_status=dict(collections.Counter(r["status"] for r in records)),
        alternate_source_groups=sum(
            r.get("source_kind") == "pinned_echols_alternate_certificate" for r in index
        ),
        groups_by_d=dict(collections.Counter(r["d"] for r in index)),
    )
    write_json(out / "summary.json", summary)
    shutil.copyfile(__file__, out / "archive_tool.py")
    print(json.dumps(summary, indent=2), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "data/datasets/current_codes")
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    if args.verify:
        verify(args.out)
    else:
        build(args.out)


if __name__ == "__main__":
    main()
