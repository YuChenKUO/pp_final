#!/usr/bin/env python3
"""Copy codes from other found dirs (independent lineages, controlled runs) into results/found when they
are larger than our best for that entry. Each copied code is verified first.

Independent lineages matter: pushing only from our latest code follows one line of descent, and on
2026-11-27 restarts from the table record in the controlled runs went further on 6 entries.

Usage: python3 -I scripts/merge_found.py DIR... (e.g. benchmarks/push_policy/results/rep*/*/found)
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOUND = ROOT / "results/found"


def scan(d):
    out = {}
    for f in Path(d).glob("a*"):
        m = re.fullmatch(r"a(\d+\.\d+\.\d+)\.(\d+)", f.name)
        if m and int(m[2]) > out.get(m[1], (0,))[0]:
            out[m[1]] = (int(m[2]), f)
    return out


def main():
    best = scan(FOUND)
    for d in sys.argv[1:]:
        for k, (M, f) in sorted(scan(d).items()):
            if M <= best.get(k, (0,))[0]:
                continue
            ok = subprocess.run(
                [sys.executable, "-I", str(ROOT / "src/verify.py"), str(f)], capture_output=True
            )
            if ok.returncode:
                print(f"{f}: INVALID, skipped")
                continue
            shutil.copy(f, FOUND / f.name)
            print(f"A({k.replace('.', ',')}) {best.get(k, (0,))[0]} -> {M} from {f}")
            best[k] = (M, FOUND / f.name)


if __name__ == "__main__":
    main()
