#!/usr/bin/env python3
"""Generate Phase-1 baseline quality summary from benchmark matrix CSV."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def to_float(v: str) -> float | None:
    try:
        if v == "":
            return None
        return float(v)
    except Exception:
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--in-csv",
        type=Path,
        default=Path("gem5/results/benchmark_matrix_v2_wsl.csv"),
    )
    ap.add_argument(
        "--out-csv",
        type=Path,
        default=Path("results/phase1_baseline_report.csv"),
    )
    args = ap.parse_args()

    if not args.in_csv.exists():
        raise SystemExit(f"Missing {args.in_csv}")

    rows = []
    with args.in_csv.open(newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            ref = to_float(row.get("base_ref_cycles", ""))
            opt = to_float(row.get("base_opt_cycles", ""))
            xsc = to_float(row.get("xsc_cycles", ""))
            if ref is None or opt is None or xsc is None or ref <= 0 or opt <= 0 or xsc <= 0:
                continue
            rows.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "ref_cycles": int(ref),
                    "opt_cycles": int(opt),
                    "xsc_cycles": int(xsc),
                    "ref_over_opt": ref / opt,
                    "ref_over_xsc": ref / xsc,
                    "opt_over_xsc": opt / xsc,
                }
            )

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["id"])
        w.writeheader()
        w.writerows(rows)

    better = sum(1 for r in rows if r["ref_over_opt"] > 1.0)
    worse = sum(1 for r in rows if r["ref_over_opt"] < 1.0)
    print(f"Wrote {args.out_csv} ({len(rows)} workloads)")
    print(f"opt baseline better than ref in {better} rows; worse in {worse} rows")


if __name__ == "__main__":
    main()
