#!/bin/bash
# After the daily GPU quota resets (00:00 UTC+8), run a PT hunt over a target list on the GPU with the
# least memory in use (excluding EXCLUDE). Usage: scripts/at_midnight.sh EXCLUDE_GPU LISTFILE SECONDS
set -u
cd "$(dirname "$0")/.." || exit
exclude=$1 list=$2 secs=$3
until [ "$(date +%H)" = "00" ] && [ "$(date +%M)" -ge 5 ]; do sleep 60; done
gpu=$(nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits |
      awk -F', ' -v ex="$exclude" '$1 != ex {print $2, $1}' | sort -n | head -1 | cut -d' ' -f2)
echo "$(date) using GPU $gpu"
BIN=bin/cwsa_exp2 WALKS=2048 MODE="-pt 0.3 3.0" LOG=logs/hunt_pt_H1.log LIST="$list" scripts/hunt.sh "$gpu" "$secs"
echo "$(date) done"
