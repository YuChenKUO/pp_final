#!/bin/bash
# Write the best code of every entry in found/ to submit/ in Brouwer's 0/1 format (skips existing files).
set -u
cd "$(dirname "$0")"
mkdir -p submit
for f in $(ls found | sort -t. -k1,1 -k2,2 -k3,3 -k4,4n); do
    key=${f%.*}
    best=$(ls found | grep "^$key\." | sort -t. -k4,4n | tail -1)
    [ "$f" = "$best" ] || continue
    rm -f submit/"$key".*[0-9] 2>/dev/null
    [ -f "submit/$f" ] || python3 -I verify.py "found/$f" -b "submit/$f" | tail -1
done
ls submit | wc -l
