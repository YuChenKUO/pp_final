#!/usr/bin/env bash
# Verify every certificate behind the paper's bound claims with the independent checker src/verify.py:
# the 56 constructions of Appendix A (docs/results/lower-bounds.csv) and the 9 codes that exceed the
# 2026-12-15 table (docs/results/new-records.csv). Certificates live in results/found/aN.D.W.M.
set -eu
cd "$(dirname "$0")/.."
fail=0
for csv in docs/results/lower-bounds.csv docs/results/new-records.csv; do
  while IFS=, read -r n d w _ size _; do
    f=results/found/a$n.$d.$w.$size
    if out=$(python3 -I src/verify.py "$f" 2>&1); then echo "$out"; else echo "FAIL $f: $out"; fail=1; fi
  done < <(tail -n +2 "$csv")
done
exit $fail
