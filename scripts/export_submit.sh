#!/bin/bash
# Write the best code of every entry in results/found/ to results/submit/
# in Brouwer's 0/1 format (skips existing files).
set -u
cd "$(dirname "$0")/.." || exit
mkdir -p results/submit
for f in $(ls results/found | sort -t. -k1,1 -k2,2 -k3,3 -k4,4n); do
    key=${f%.*}
    best=$(ls results/found | grep "^$key\." | sort -t. -k4,4n | tail -1)
    [ "$f" = "$best" ] || continue
    rm -f results/submit/"$key".*[0-9] 2>/dev/null
    [ -f "results/submit/$f" ] || python3 -I src/verify.py "results/found/$f" -b "results/submit/$f" | tail -1
done
ls results/submit | wc -l
