#!/usr/bin/env python3
"""Independent checker for a code file written by cwsa: python3 src/verify.py code.txt [-b out.txt]
Checks every word has weight w and length <= n, all words distinct, pairwise distance >= d.
With -b, also writes the code as one n-character 0/1 string per line (the format of the code
files on Brouwer's table: character k = coordinate k)."""

import itertools
import re
import sys

lines = open(sys.argv[1]).read().splitlines()
n, d, w, M = map(int, re.findall(r"[ndwM]=(\d+)", lines[0]))
words = [sum(1 << int(b) for b in l.split()) for l in lines[1:] if l.strip()]

assert len(words) == M, f"expected {M} words, got {len(words)}"
assert all(bin(x).count("1") == w and x < (1 << n) for x in words), "bad weight or length"
worst = min(bin(a ^ b).count("1") for a, b in itertools.combinations(words, 2))
assert worst >= d, f"min distance {worst} < {d}"
print(f"OK: A({n},{d},{w}) >= {M}  (min distance {worst})")

if len(sys.argv) > 3 and sys.argv[2] == "-b":
    with open(sys.argv[3], "w") as f:
        f.writelines("".join("1" if x >> k & 1 else "0" for k in range(n)) + "\n" for x in words)
    print(f"wrote {M} words as 0/1 strings to {sys.argv[3]}")
