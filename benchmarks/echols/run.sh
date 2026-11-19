#!/usr/bin/env bash
set -euo pipefail
bench_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
python3 "$bench_dir/prepare.py"
exec python3 "$bench_dir/benchmark.py" "$@"
