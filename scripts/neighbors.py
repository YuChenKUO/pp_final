#!/usr/bin/env python3
"""Derive codes for neighbouring table entries from our best codes, and keep those that beat the table.

For an (n,d,w) code and a coordinate i: the words with 0 at i give an (n-1,d,w) code, the words with 1 at
i give an (n-1,d,w-1) code (delete coordinate i). Complements map w to n-w. The best coordinate is used.
Codes that beat the table (data/seeds/live/table.tsv) are written to results/found/ and verified.

Usage: python3 -I scripts/neighbors.py [--table data/seeds/live/table.tsv]
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOUND = ROOT / "results/found"


def read(path):
    lines = path.read_text().splitlines()
    n, d, w = map(int, re.findall(r"[ndw]=(\d+)", lines[0])[:3])
    return n, d, w, [sum(1 << int(b) for b in ln.split()) for ln in lines[1:] if ln.strip()]


def read_any(path, n, w):
    """Brouwer file formats: 0/1 strings, $BASE=16 hex words, $BASE=16 + $N= packed hex."""
    text = [ln for ln in path.read_text().splitlines() if not ln.startswith("#")]
    if text[0].startswith("$BASE=16") and len(text) > 1 and text[1].startswith("$N="):
        k = (int(text[1][3:]) + 3) // 4
        s = "".join(c for ln in text[2:] for c in ln if c in "0123456789abcdefABCDEF")
        words = [int(s[i : i + k], 16) for i in range(0, len(s) - k + 1, k)]
    elif text[0].startswith("$BASE=16"):
        words = [int(ln, 16) for ln in text[1:] if ln.strip()]
    else:
        words = [sum(1 << i for i, ch in enumerate(ln.strip()) if ch == "1") for ln in text if ln.strip()]
    return [x for x in words if bin(x).count("1") == w and x < (1 << n)]


def write(path, n, d, w, words):
    with open(path, "w") as f:
        f.write(f"# n={n} d={d} w={w} M={len(words)}  (one word per line: positions of the 1s, 0-based)\n")
        f.writelines(" ".join(str(i) for i in range(n) if x >> i & 1) + "\n" for x in words)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default=str(ROOT / "data/seeds/live/table.tsv"))
    ap.add_argument("--seeds", default="", help="also use the record codes in this dir (d*/a*)")
    a = ap.parse_args()
    table = {}
    for line in open(a.table):
        n, d, w, lb, *_ = line.split("\t")
        table[(int(n), int(d), int(w))] = int(lb)
    best = {}
    for f in FOUND.iterdir():
        m = re.fullmatch(r"a(\d+)\.(\d+)\.(\d+)\.(\d+)", f.name)
        if m:
            k = tuple(map(int, m.groups()[:3]))
            if int(m[4]) > best.get(k, (0,))[0]:
                best[k] = (int(m[4]), f)
    sources = sorted(best.items())
    if a.seeds:  # also the table's own record codes
        for f in sorted(Path(a.seeds).glob("d*/a*")):
            m = re.match(r"a(\d+)\.(\d+)\.(\d+)\.(\d+)", f.name)
            if m:
                sources.append((tuple(map(int, m.groups()[:3])), (int(m[4]), f)))
    for (n, d, w), (M, f) in sources:
        if re.match(r"# n=\d+ d=\d+ w=\d+", f.read_text()):
            _, _, _, words = read(f)
        else:
            words = read_any(f, n, w)
        for i in range(n):
            low = (1 << i) - 1
            for bit, w2 in ((0, w), (1, w - 1)):
                sub = [(x & low) | ((x >> (i + 1)) << i) for x in words if (x >> i & 1) == bit]
                for ww, cw in ((w2, sub), (n - 1 - w2, [~x & ((1 << (n - 1)) - 1) for x in sub])):
                    key = (n - 1, d, ww)
                    if key in table and len(cw) > max(table[key], best.get(key, (0,))[0]):
                        out = FOUND / f"a{n - 1}.{d}.{ww}.{len(cw)}"
                        write(out, n - 1, d, ww, cw)
                        ok = (
                            subprocess.run(
                                [sys.executable, "-I", str(ROOT / "src/verify.py"), str(out)],
                                capture_output=True,
                            ).returncode
                            == 0
                        )
                        print(
                            f"A{key} >= {len(cw)} from A({n},{d},{w})={M} coord {i} bit {bit}"
                            f" (table {table[key]}) {'verified' if ok else 'INVALID'}"
                        )
                        if ok:
                            best[key] = (len(cw), out)
                        else:
                            out.unlink()


if __name__ == "__main__":
    main()
