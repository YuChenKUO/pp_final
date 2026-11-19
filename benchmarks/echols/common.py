"""File interchange and independent certificate verification (standard library only)."""

import hashlib
import itertools
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(words, n, d, w, size=None):
    if size is not None and len(words) != size:
        raise ValueError(f"expected {size} words, got {len(words)}")
    if not words or len(set(words)) != len(words):
        raise ValueError("empty or duplicate words")
    if any(x < 0 or x >= (1 << n) or x.bit_count() != w for x in words):
        raise ValueError("bad length or weight")
    minimum = min(((a ^ b).bit_count() for a, b in itertools.combinations(words, 2)), default=n)
    if minimum < d:
        raise ValueError(f"min distance {minimum} < {d}")
    return minimum


def read_binary(path, n):
    lines = [line.strip() for line in Path(path).read_text().splitlines() if line.strip()]
    if any(len(line) != n or set(line) - {"0", "1"} for line in lines):
        raise ValueError("bad binary code format")
    return [sum(1 << b for b, ch in enumerate(line) if ch == "1") for line in lines]


def read_positions(path, n, d, w):
    lines = Path(path).read_text().splitlines()
    if not lines:
        raise ValueError("empty output")
    header = re.findall(r"[ndwM]=(\d+)", lines[0])
    if len(header) != 4 or list(map(int, header[:3])) != [n, d, w]:
        raise ValueError("wrong code header")
    words = []
    for line in lines[1:]:
        if not line.strip():
            continue
        bits = list(map(int, line.split()))
        if len(bits) != len(set(bits)) or any(b < 0 or b >= n for b in bits):
            raise ValueError("bad or duplicate coordinate")
        words.append(sum(1 << b for b in bits))
    if len(words) != int(header[3]):
        raise ValueError("header count mismatch")
    return words


def write_binary(path, words, n):
    Path(path).write_text("".join("".join(str(x >> b & 1) for b in range(n)) + "\n" for x in words))


def write_positions(path, words, n, d, w):
    Path(path).write_text(
        f"# n={n} d={d} w={w} M={len(words)}\n"
        + "".join(" ".join(str(b) for b in range(n) if x >> b & 1) + "\n" for x in words)
    )
