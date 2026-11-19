#!/bin/bash
# Download the record codes linked from Brouwer's table for one d into data/seeds/d<d>/.
# Usage: scripts/fetch_seeds.sh 8
set -eu
cd "$(dirname "$0")/.." || exit
d=$1
mkdir -p data/seeds/d$d
curl -s https://aeb.win.tue.nl/codes/Andw.html | grep -oE "href=\"cwc/d$d/a[^\"]*\"" | sed 's/href="//; s/"$//' | sort -u |
while read -r l; do curl -s -o "data/seeds/d$d/$(basename "$l")" "https://aeb.win.tue.nl/codes/$l"; done
ls data/seeds/d$d | wc -l
