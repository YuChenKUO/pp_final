#!/usr/bin/env python3
"""Independent checker for cwsa position files: python3 src/verify.py code.txt [-b out.txt].

Checks count, coordinates, weight, distinctness and pairwise distance >= d.
With -b, exports n-character binary strings (character k = coordinate k).
"""

import itertools
import re
import sys

lines = open(sys.argv[1]).read().splitlines()
header = re.match(r"^# n=(\d+) d=(\d+) w=(\d+) M=(\d+)(?:\s|$)", lines[0]) if lines else None
if header is None:
    raise ValueError("missing or malformed code header")
n, d, w, size = map(int, header.groups())
if not 1 <= n <= 64 or not 1 <= w <= n or d < 1 or size < 1:
    raise ValueError("invalid header parameters")
words = []
for line in lines[1:]:
    if not line.strip():
        continue
    tokens = line.split()
    if any(not token.isdecimal() for token in tokens):
        raise ValueError("invalid coordinate")
    positions = list(map(int, tokens))
    if len(set(positions)) != len(positions) or any(bit >= n for bit in positions):
        raise ValueError("duplicate or out-of-range coordinate")
    if len(positions) != w:
        raise ValueError("wrong weight")
    words.append(sum(1 << bit for bit in positions))
if len(words) != size or len(set(words)) != size:
    raise ValueError("wrong word count or duplicate words")
worst = min(((a ^ b).bit_count() for a, b in itertools.combinations(words, 2)), default=n)
if worst < d:
    raise ValueError(f"min distance {worst} < {d}")
print(f"OK: A({n},{d},{w}) >= {size}  (min distance {worst})")

if len(sys.argv) > 3 and sys.argv[2] == "-b":
    with open(sys.argv[3], "w") as f:
        f.writelines("".join("1" if x >> bit & 1 else "0" for bit in range(n)) + "\n" for x in words)
    print(f"wrote {size} words as 0/1 strings to {sys.argv[3]}")
