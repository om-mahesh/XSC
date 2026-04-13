#!/usr/bin/env bash
# Table III / gem5 XSC vs baseline driver. Delegates to ../gem5/run_benchmarks.py
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$DIR/../gem5/run_benchmarks.py" "$@"
