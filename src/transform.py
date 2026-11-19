#!/usr/bin/env python3
"""Turn a neighbouring code into a seed for (n,d,w) (Echols-style neighbour seeding).
  python3 transform.py lengthen IN OUT   (n-1,d,w) code -> (n,d,w): append a 0 coordinate
  python3 transform.py shorten  IN OUT   (n+1,d,w) code -> (n,d,w): keep the words that are 0 on the
                                         coordinate with most zeros, then delete that coordinate
IN may be a Brouwer file (0/1 strings, $BASE=16 hex, $N= packed hex) or a cwsa output file; its
n,d,w are taken from the file name a<n>.<d>.<w>.<M>[H] or the cwsa header. OUT is cwsa format."""

import os
import re
import sys


def read(path):
    text = open(path).read().splitlines()
    head = re.findall(r"[ndw]=(\d+)", text[0]) if text and text[0].startswith("#") else None
    n, d, w = (
        map(int, head[:3])
        if head
        else map(int, re.match(r"a(\d+)\.(\d+)\.(\d+)\.", os.path.basename(path)).groups())
    )
    words = []
    if text[0].startswith("#"):
        words = [sum(1 << int(b) for b in l.split()) for l in text[1:] if l.strip()]
    elif text[0].startswith("$BASE=16") and len(text) > 1 and text[1].startswith("$N="):
        k = (int(text[1][3:]) + 3) // 4
        s = "".join(c for l in text[2:] for c in l if c in "0123456789abcdefABCDEF")
        words = [int(s[i : i + k], 16) for i in range(0, len(s) - k + 1, k)]
    elif text[0].startswith("$BASE=16"):
        words = [int(l, 16) for l in text[1:] if l.strip()]
    else:
        words = [sum(1 << i for i, ch in enumerate(l.strip()) if ch == "1") for l in text if l.strip()]
    assert all(bin(x).count("1") == w and x < (1 << n) for x in words), f"{path}: not a ({n},{d},{w}) code"
    return n, d, w, words


def write(path, n, d, w, words):
    with open(path, "w") as f:
        f.write(f"# n={n} d={d} w={w} M={len(words)}  (one word per line: positions of the 1s, 0-based)\n")
        f.writelines(" ".join(str(i) for i in range(n) if x >> i & 1) + "\n" for x in words)


op, src, dst = sys.argv[1:4]
n, d, w, words = read(src)
if op == "lengthen":
    write(dst, n + 1, d, w, words)  # new coordinate n is 0 everywhere
    print(f"({n},{d},{w}) M={len(words)} -> ({n + 1},{d},{w}) M={len(words)}")
elif op == "shorten":
    i = max(range(n), key=lambda b: sum(not (x >> b & 1) for x in words))
    low = (1 << i) - 1
    kept = [(x & low) | ((x >> (i + 1)) << i) for x in words if not (x >> i & 1)]
    write(dst, n - 1, d, w, kept)
    print(f"({n},{d},{w}) M={len(words)} -> ({n - 1},{d},{w}) M={len(kept)} (deleted coordinate {i})")
else:
    sys.exit(__doc__)
