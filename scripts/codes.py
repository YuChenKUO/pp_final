"""Read and write constant-weight code files as lists of int bitmasks.

Formats: cwsa position files ("# n=.. d=.. w=.. M=.." header, positions of the 1s per line) and the
Brouwer table files (0/1 strings, $BASE=16 hex words, $BASE=16 + $N= packed hex, optional # comments).
"""

import re


def read_code(path, n, w):
    lines = open(path).read().splitlines()
    if lines and re.match(r"# n=\d+ d=\d+ w=\d+", lines[0]):
        return [sum(1 << int(b) for b in ln.split()) for ln in lines[1:] if ln.strip()]
    text = [ln for ln in lines if not ln.startswith("#")]
    if text[0].startswith("$BASE=16") and len(text) > 1 and text[1].startswith("$N="):
        k = (int(text[1][3:]) + 3) // 4
        s = "".join(c for ln in text[2:] for c in ln if c in "0123456789abcdefABCDEF")
        words = [int(s[i : i + k], 16) for i in range(0, len(s) - k + 1, k)]
    elif text[0].startswith("$BASE=16"):
        words = [int(ln, 16) for ln in text[1:] if ln.strip()]
    else:
        words = [sum(1 << i for i, ch in enumerate(ln.strip()) if ch == "1") for ln in text if ln.strip()]
    return [x for x in words if bin(x).count("1") == w and x < (1 << n)]


def write_code(path, n, d, w, words):
    with open(path, "w") as f:
        f.write(f"# n={n} d={d} w={w} M={len(words)}  (one word per line: positions of the 1s, 0-based)\n")
        f.writelines(" ".join(str(i) for i in range(n) if x >> i & 1) + "\n" for x in words)
