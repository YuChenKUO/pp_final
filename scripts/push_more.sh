#!/bin/bash
# Continue pushing: first the entries still improving in START_LOG, then one more pass over every entry
# (with further rounds for whatever improves). Usage: BIN=... MODE=... WALKS=... START_LOG=... scripts/push_more.sh GPU SECONDS
set -u
cd "$(dirname "$0")/.." || exit
gpu=$1 secs=$2
scripts/push_rounds.sh "$gpu" "$secs" 10
mkdir -p logs/hunt_push_first && mv logs/hunt_push_r*.log logs/hunt_push_first/ 2>/dev/null
env -u START_LOG scripts/push_rounds.sh "$gpu" "$secs" 8
