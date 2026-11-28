#!/usr/bin/env python3
"""Independent checker for cwsa position files: python3 src/verify.py code.txt [-b out.txt]."""

import itertools
import re
import sys
from pathlib import Path

HEADER = re.compile(r"^# n=(\d+) d=(\d+) w=(\d+) M=(\d+)(?:\s|$)")


def position_header(line):
    header = HEADER.match(line)
    if header is None:
        raise ValueError("missing or malformed code header")
    n, d, w, size = map(int, header.groups())
    if not 1 <= n <= 64 or not 1 <= w <= n or d < 1 or size < 1:
        raise ValueError("invalid header parameters")
    return n, d, w, size


def read_position_code(path, expected=None):
    """Read one certificate and match the requested (n, d, w) before checking its words."""
    with Path(path).open() as stream:
        n, d, w, size = position_header(stream.readline())
        if expected is not None and (n, d, w) != expected:
            raise ValueError(f"wrong code header: expected {expected}, got {(n, d, w)}")
        words = []
        for line in stream:
            tokens = line.split()
            if not tokens:
                continue
            if any(not token.isdecimal() for token in tokens):
                raise ValueError("invalid coordinate")
            positions = list(map(int, tokens))
            if len(set(positions)) != len(positions) or any(bit >= n for bit in positions):
                raise ValueError("duplicate or out-of-range coordinate")
            words.append(sum(1 << bit for bit in positions))
    if len(words) != size:
        raise ValueError("header count mismatch")
    return (n, d, w), words


def read_positions(path, n, d, w):
    return read_position_code(path, expected=(n, d, w))[1]


def check(words, n, d, w, size=None):
    if size is not None and len(words) != size:
        raise ValueError(f"expected {size} words, got {len(words)}")
    if not words or len(set(words)) != len(words):
        raise ValueError("empty or duplicate words")
    if any(x < 0 or x >= 1 << n or x.bit_count() != w for x in words):
        raise ValueError("bad length or weight")
    minimum = min(((a ^ b).bit_count() for a, b in itertools.combinations(words, 2)), default=n)
    if minimum < d:
        raise ValueError(f"min distance {minimum} < {d}")
    return minimum


def main():
    (n, d, w), words = read_position_code(sys.argv[1])
    worst = check(words, n, d, w)
    print(f"OK: A({n},{d},{w}) >= {len(words)}  (min distance {worst})")
    if len(sys.argv) > 3 and sys.argv[2] == "-b":
        with Path(sys.argv[3]).open("w") as stream:
            stream.writelines("".join("1" if x >> bit & 1 else "0" for bit in range(n)) + "\n" for x in words)
        print(f"wrote {len(words)} words as 0/1 strings to {sys.argv[3]}")


if __name__ == "__main__":
    main()
