#!/usr/bin/env python3
"""How big is the orbit graph for a prescribed automorphism group?  (Dzoba, arXiv:2610.24025, searches the
independent sets of this graph instead of the words themselves.)

For (n, d, w) and the groups  C_n  and  AGL(1,p)-subgroups {x -> a x + b : a in <order k>} on p points
(+ fixed points up to n), estimate by sampling:
  - |G|,
  - the number of orbits of weight-w words whose own words are pairwise >= d apart ("valid orbits", the
    vertices of the graph),
  - M / |G|: how many orbits a code of the table's size M needs.
Usage: python3 -I src/orbit_estimate.py table.html n,d,w [n,d,w ...]   (table.html: saved Brouwer page)"""

import re
import sys
from math import comb

import numpy as np

SAMPLES = 4000


def is_prime(p):
    return p > 1 and all(p % q for q in range(2, int(p**0.5) + 1))


def prim_root(p):
    fac = [q for q in range(2, p) if (p - 1) % q == 0 and is_prime(q)]
    return next(r for r in range(2, p) if all(pow(r, (p - 1) // q, p) != 1 for q in fac))


def groups(n):
    """(name, permutation array of shape |G| x n) for the cyclic group and affine subgroups."""
    out = [(f"C{n}", np.array([[(x + b) % n for x in range(n)] for b in range(n)]))]
    for p in range(max(5, n - 2), n + 1):
        if not is_prime(p):
            continue
        r = prim_root(p)
        for k in sorted(q for q in range(1, p) if (p - 1) % q == 0):
            if not 40 <= p * k <= 4000:
                continue
            a_set = sorted({pow(r, ((p - 1) // k) * i, p) for i in range(k)})
            perms = [[(a * x + b) % p if x < p else x for x in range(n)] for a in a_set for b in range(p)]
            out.append((f"AGL1({p})[k={k}]+{n - p}fix", np.array(perms)))
    return out


def estimate(n, d, w, perms, rng):
    """Returns (fraction of weight-w words in valid orbits, estimated number of valid orbits)."""
    valid_words = 0
    valid_orbits = 0.0
    for _ in range(SAMPLES):
        S = rng.choice(n, w, replace=False)
        img = np.bitwise_or.reduce(np.left_shift(np.uint64(1), perms[:, S].astype(np.uint64)), axis=1)
        x = np.bitwise_or.reduce(np.left_shift(np.uint64(1), S.astype(np.uint64)))
        moved = img[img != x]
        if len(moved) and np.bitwise_count(moved ^ x).min() < d:
            continue
        size = len(np.unique(img))
        valid_words += 1
        valid_orbits += 1.0 / size
    return valid_words / SAMPLES, comb(n, w) * valid_orbits / SAMPLES


def main():
    page = open(sys.argv[1]).read()
    table = {}
    for dd, nn, _, ww, mm in re.findall(r'href="cwc/d(\d+)/a(\d+)\.(\d+)\.(\d+)\.(\d+)', page):
        k = (int(nn), int(dd), int(ww))
        table[k] = max(table.get(k, 0), int(mm))
    rng = np.random.default_rng(1)
    for spec in sys.argv[2:]:
        n, d, w = map(int, spec.split(","))
        M = table.get((n, d, w))
        print(f"\nA({n},{d},{w})  C(n,w) = {comb(n, w):.3g}  table M = {M}")
        print(f"  {'group':<24}{'|G|':>6}{'valid words':>13}{'valid orbits':>14}{'orbits in code':>16}")
        for name, perms in groups(n):
            frac, V = estimate(n, d, w, perms, rng)
            per = f"{M / len(perms):.1f}" if M else "-"
            print(f"  {name:<24}{len(perms):>6}{frac:>13.4f}{V:>14.3g}{per:>16}")


if __name__ == "__main__":
    main()
