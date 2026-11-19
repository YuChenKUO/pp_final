#!/bin/bash
# Wait until process PID exits, then run the rest of the arguments.
# (Waiting on a PID, not a pgrep pattern: a pattern also matches this script's own command line.)
# Usage: scripts/after.sh PID command args...
set -u
pid=$1; shift
while kill -0 "$pid" 2> /dev/null; do sleep 30; done
exec "$@"
