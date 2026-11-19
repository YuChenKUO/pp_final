#!/usr/bin/env python3
"""For every code in results/found/: verify it and compare its size with the current Brouwer table entry.
Usage: python3 -I src/status.py data/table/andw_now.html
(save the page first: curl -s .../Andw.html -o data/table/andw_now.html)"""

import os
import re
import subprocess
import sys
from pathlib import Path

FOUND = Path(__file__).resolve().parents[1] / "results/found"
VERIFY = Path(__file__).with_name("verify.py")

page = open(sys.argv[1]).read()
table = {}
for d, n, _, w, M in re.findall(r'href="cwc/d(\d+)/a(\d+)\.(\d+)\.(\d+)\.(\d+)', page):
    k = (int(n), int(d), int(w))
    table[k] = max(table.get(k, 0), int(M))
best = {}
for f in os.listdir(FOUND):
    m = re.match(r"a(\d+)\.(\d+)\.(\d+)\.(\d+)$", f)
    if m:
        k = tuple(map(int, m.groups()[:3]))
        best[k] = max(best.get(k, 0), int(m[4]))
print(f"{'entry':<12} {'table':>6} {'ours':>6}  status")
for k in sorted(best):
    n, d, w = k
    f = FOUND / f"a{n}.{d}.{w}.{best[k]}"
    ok = subprocess.run([sys.executable, "-I", str(VERIFY), str(f)], capture_output=True, text=True)
    t = table.get(k)
    st = (
        "INVALID"
        if ok.returncode
        else (f"NEW +{best[k] - t}" if t and best[k] > t else "not new" if t else "no table entry")
    )
    print(f"A({n},{d},{w})".ljust(12), f"{t or '-':>6} {best[k]:>6}  {st}")
