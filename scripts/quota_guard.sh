#!/bin/bash
# Keep a reserve of GPU quota for the user: every minute read the remaining daily quota from ws-status and,
# once it drops below RESERVE_SECONDS, stop every cwsa search and hunt/scaling/combo driver of this user.
# Usage: scripts/quota_guard.sh RESERVE_SECONDS     (e.g. 16200 = 4.5 h)
set -u
reserve=$1
while true; do
    left=$(ws-status 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' | sed -n 's/.*GPU quota remaining: *\(-\?[0-9]*\) secs.*/\1/p')
    if [ -n "$left" ] && [ "$left" -lt "$reserve" ]; then
        echo "$(date '+%F %T') quota $left s < reserve $reserve s: stopping searches"
        pkill -u "$USER" -f '^/bin/bash (\./)?scripts/(hunt|scaling|combo|push|lns_all|exchange_all)\.sh'
        pkill -u "$USER" -f '^(\./)?bin/cwsa'
    fi
    sleep 60
done
