#!/bin/bash
# Repeatedly push our records: each round tries best+1 for every entry that improved in the previous
# round (round 1: every entry in found/), until a round improves nothing or MAXROUNDS is reached.
# Usage: BIN=... MODE=... WALKS=... ./push_rounds.sh GPU SECONDS MAXROUNDS
set -u
cd "$(dirname "$0")"
gpu=$1 secs=$2 maxr=$3
best_files() {  # best code per entry, optionally restricted to the keys given on stdin
    ls found | awk -F. '{k=$1"."$2"."$3; if (!(k in m) || $4+0 > m[k]) {m[k]=$4+0; f[k]=$0}} END {for (k in f) print k, f[k]}' | sort
}
keys=$(best_files | cut -d' ' -f1)
if [ -n "${START_LOG:-}" ]; then  # start from the entries that improved in an earlier hunt log
    keys=$(grep "found=1" "$START_LOG" | sed 's/^A(\([0-9]*\),\([0-9]*\),\([0-9]*\)).*/a\1.\2.\3/')
fi
for round in $(seq 1 "$maxr"); do
    list=$(dirname "$0")/../lists/push_round$round.txt
    best_files | while read -r k f; do echo "$keys" | grep -qx "$k" && echo "found/$f"; done > "$list"
    [ -s "$list" ] || break
    log=hunt_push_r$round.log
    rm -f "$log"
    LOG=$log LIST=$list ./hunt.sh "$gpu" "$secs"
    keys=$(grep "found=1" "$log" | sed 's/^A(\([0-9]*\),\([0-9]*\),\([0-9]*\)).*/a\1.\2.\3/')
    echo "$(date +%H:%M) round $round: $(echo "$keys" | grep -c .) improved"
    [ -n "$keys" ] || break
done
