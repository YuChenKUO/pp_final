#!/bin/bash
# Repeated LNS: each round runs lns_all.sh (K, falling back to 4) on the best code of every entry that
# improved in the previous round, starting from the entries that improved in START_LOG.
# Usage: START_LOG=lns_x.log scripts/lns_rounds.sh GPU K SECONDS MAXROUNDS
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 K=$2 secs=$3 maxr=$4
keys=$(grep "exchange after" "$START_LOG" | sed 's/^a\([0-9]*\)\.\([0-9]*\)\.\([0-9]*\)\..*/a\1.\2.\3/')
for round in $(seq 1 "$maxr"); do
    [ -n "$keys" ] || break
    list=data/lists/lns_round$round.txt
    ls results/found | awk -F. '{k=$1"."$2"."$3; if (!(k in m) || $4+0 > m[k]) {m[k]=$4+0; f[k]=$0}} END {for (k in f) print k, f[k]}' |
        while read -r k f; do echo "$keys" | grep -qx "$k" && echo "results/found/$f"; done > "$list"
    log=logs/lns_r$round.log
    rm -f "$log"
    LOG=$log LIST=$list scripts/lns_all.sh "$gpu" "$K" "$secs"
    keys=$(grep "exchange after" "$log" | sed 's/^a\([0-9]*\)\.\([0-9]*\)\.\([0-9]*\)\..*/a\1.\2.\3/')
    echo "$(date +%H:%M) LNS round $round: $(echo "$keys" | grep -c .) improved"
done
