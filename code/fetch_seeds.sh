#!/bin/bash
# Download the record codes linked from Brouwer's table for one d into seeds/d<d>/.
# Usage: ./fetch_seeds.sh 8
set -eu
cd "$(dirname "$0")"
d=$1
mkdir -p seeds/d$d
curl -s https://aeb.win.tue.nl/codes/Andw.html | grep -oE "href=\"cwc/d$d/a[^\"]*\"" | sed 's/href="//; s/"$//' | sort -u |
while read -r l; do curl -s -o "seeds/d$d/$(basename "$l")" "https://aeb.win.tue.nl/codes/$l"; done
ls seeds/d$d | wc -l
