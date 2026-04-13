#!/usr/bin/env bash
# Run full gem5 evaluation (reference trio + 24-workload matrix), then sync paper tables.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/gem5"
echo "=== run_benchmarks.py (XSC + SW-SC + deterministic MAC) ==="
python3 run_benchmarks.py
echo "=== run_benchmark_matrix.py (24 workloads × XSC + SW-SC) ==="
python3 run_benchmark_matrix.py
cd "$ROOT"
echo "=== sync_paper_from_gem5.py ==="
python3 scripts/sync_paper_from_gem5.py
echo "=== generate_fig_speedup_twin.py ==="
python3 scripts/generate_fig_speedup_twin.py
echo "Done. Rebuild paper: cd paper && pdflatex main.tex"
