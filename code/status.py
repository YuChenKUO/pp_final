#!/usr/bin/env python3
"""For every code in found/: verify it and compare its size with the current Brouwer table entry.
Usage: python3 -I status.py andw.html   (save the page first: curl -s .../Andw.html -o andw.html)"""
import os, re, subprocess, sys

page = open(sys.argv[1]).read()
table = {}
for d, n, d2, w, M in re.findall(r'href="cwc/d(\d+)/a(\d+)\.(\d+)\.(\d+)\.(\d+)', page):
    k = (int(n), int(d), int(w))
    table[k] = max(table.get(k, 0), int(M))
best = {}
for f in os.listdir("found"):
    m = re.match(r"a(\d+)\.(\d+)\.(\d+)\.(\d+)$", f)
    if m:
        k = tuple(map(int, m.groups()[:3]))
        best[k] = max(best.get(k, 0), int(m[4]))
print(f"{'entry':<12} {'table':>6} {'ours':>6}  status")
for k in sorted(best):
    n, d, w = k
    f = f"found/a{n}.{d}.{w}.{best[k]}"
    ok = subprocess.run([sys.executable, "-I", "verify.py", f], capture_output=True, text=True)
    t = table.get(k)
    st = "INVALID" if ok.returncode else ("NEW +%d" % (best[k] - t) if t and best[k] > t else "not new" if t else "no table entry")
    print(f"A({n},{d},{w})".ljust(12), f"{t or '-':>6} {best[k]:>6}  {st}")
