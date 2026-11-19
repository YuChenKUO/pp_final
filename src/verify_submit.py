#!/usr/bin/env python3
"""Independent check of the files that will be mailed: python3 src/verify_submit.py results/submit/*
Each file is named a<n>.<d>.<w>.<M> and holds M lines, each an n-character 0/1 string.
Checks line count, length, weight, distinctness and pairwise distance >= d (numpy, all pairs)."""

import os
import re
import sys

import numpy as np

bad = 0
for path in sys.argv[1:]:
    n, d, w, M = map(int, re.match(r"a(\d+)\.(\d+)\.(\d+)\.(\d+)$", os.path.basename(path)).groups())
    rows = [l.strip() for l in open(path) if l.strip()]
    errs = []
    if len(rows) != M:
        errs.append(f"{len(rows)} lines, expected {M}")
    if any(len(r) != n or set(r) - {"0", "1"} for r in rows):
        errs.append("bad line length or characters")
    A = np.array([[c == "1" for c in r] for r in rows], dtype=np.int32)
    if (A.sum(1) != w).any():
        errs.append("bad weight")
    dist = (A[:, None, :] != A[None, :, :]).sum(2) if len(rows) <= 1500 else None
    if dist is None:  # large codes: blockwise to bound memory
        mind = n
        for i in range(0, len(rows), 500):
            blk = (A[i : i + 500, None, :] != A[None, :, :]).sum(2)
            for k in range(blk.shape[0]):
                blk[k, i + k] = n + 1
            mind = min(mind, blk.min())
    else:
        np.fill_diagonal(dist, n + 1)
        mind = dist.min()
    if mind < d:
        errs.append(f"min distance {mind} < {d}")
    print(
        f"{os.path.basename(path):<16} {'OK' if not errs else 'FAIL: ' + '; '.join(errs)}  (min distance {mind})"
    )
    bad += bool(errs)
print(f"{len(sys.argv) - 1 - bad}/{len(sys.argv) - 1} files OK")
sys.exit(1 if bad else 0)
