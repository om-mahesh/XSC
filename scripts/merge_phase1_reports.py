#!/usr/bin/env python3
"""Merge phase1 chunk reports and emit combined summary."""
from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"


def main() -> None:
    chunk_files = sorted(RESULTS.glob("phase1_baseline_report_*.csv"))
    rows_by_id = {}
    for p in chunk_files:
        with p.open(newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            for row in r:
                row["source_file"] = p.name
                rows_by_id[row["id"]] = row

    rows = [rows_by_id[k] for k in sorted(rows_by_id.keys(), key=lambda x: int(x))]

    if not rows:
        print("No chunk report files found.")
        return

    out = RESULTS / "phase1_baseline_report_merged.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    better = sum(1 for r in rows if float(r["ref_over_opt"]) > 1.0)
    worse = sum(1 for r in rows if float(r["ref_over_opt"]) < 1.0)
    print(f"Wrote {out} ({len(rows)} rows)")
    print(f"opt better in {better} rows, worse in {worse} rows")


if __name__ == "__main__":
    main()
