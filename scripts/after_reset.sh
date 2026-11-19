#!/bin/bash
# Wait until just after the daily GPU-quota reset (00:02 UTC+8), then run the given command.
# Usage: scripts/after_reset.sh command args...
set -u
until [ "$(date +%H)" = "00" ] && [ "$(date +%M)" -ge 2 ]; do sleep 30; done
exec "$@"
