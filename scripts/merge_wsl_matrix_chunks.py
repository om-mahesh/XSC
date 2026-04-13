#!/usr/bin/env python3
"""Merge chunked WSL benchmark_matrix_v2 CSV files into one deduplicated file."""
from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
IN_DIR = ROOT / "gem5" / "results"
OUT = IN_DIR / "benchmark_matrix_v2_wsl_full.csv"


def main() -> None:
    files = sorted(IN_DIR.glob("benchmark_matrix_v2_wsl*.csv"))
    rows_by_id = {}
    for p in files:
        with p.open(newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            for row in r:
                row["source_file"] = p.name
                rows_by_id[int(row["id"])] = row

    ids = sorted(rows_by_id.keys())
    rows = [rows_by_id[i] for i in ids]
    if not rows:
        raise SystemExit("No input files found")

    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {OUT} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
