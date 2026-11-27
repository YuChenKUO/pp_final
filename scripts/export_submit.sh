#!/bin/bash
# Validate and export the largest code per (n,d,w); replace older submissions only after validation.
set -euo pipefail
cd "$(dirname "$0")/.." || exit
python3 - <<'PY'
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

source = Path('results/found')
target = Path('results/submit')
target.mkdir(parents=True, exist_ok=True)
best = {}
for path in source.iterdir():
    match = re.fullmatch(r'a(\d+)\.(\d+)\.(\d+)\.(\d+)', path.name)
    if not match or not path.is_file():
        continue
    n, d, w, size = map(int, match.groups())
    key = n, d, w
    if key not in best or size > best[key][0]:
        best[key] = size, path
for (n, d, w), (size, path) in sorted(best.items()):
    # Keep existing submissions if verification or conversion fails.
    with tempfile.NamedTemporaryFile(dir=target, prefix='.export-', delete=False) as temp:
        temporary = Path(temp.name)
    try:
        header = path.read_text().splitlines()[0]
        values = list(map(int, re.findall(r'[ndwM]=(\d+)', header)))
        if values != [n, d, w, size]:
            raise ValueError(f'{path}: filename/header mismatch')
        subprocess.run([sys.executable, '-I', 'src/verify.py', str(path), '-b', str(temporary)], check=True)
        os.replace(temporary, target / path.name)
        pattern = re.compile(rf'a{n}\.{d}\.{w}\.\d+')
        for old in target.iterdir():
            if old.name != path.name and pattern.fullmatch(old.name):
                old.unlink()
    finally:
        temporary.unlink(missing_ok=True)
print(f'{len(best)} codes exported')
PY
