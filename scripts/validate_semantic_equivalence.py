#!/usr/bin/env python3
"""Phase 1: validate baseline semantic equivalence across software modes."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, type=Path, help="Input benchmark CSV.")
    ap.add_argument(
        "--out",
        type=Path,
        default=Path("results") / "baseline_semantic_checksums.csv",
        help="Output semantic check report CSV.",
    )
    ap.add_argument(
        "--mode-a-column",
        default="out_base_ref",
        help="Column with reference software output signature.",
    )
    ap.add_argument(
        "--mode-b-column",
        default="out_base_opt",
        help="Column with optimized software output signature.",
    )
    ap.add_argument(
        "--strict",
        action="store_true",
        help="Fail if any row is missing signatures or mismatched.",
    )
    args = ap.parse_args()

    rows = []
    with args.csv.open(newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            a = row.get(args.mode_a_column, "")
            b = row.get(args.mode_b_column, "")
            missing = (a == "") or (b == "")
            match = (not missing) and a == b
            rows.append(
                {
                    "id": row.get("id", ""),
                    "name": row.get("name", ""),
                    "mode_a": args.mode_a_column,
                    "mode_b": args.mode_b_column,
                    "sig_a": a,
                    "sig_b": b,
                    "missing": int(missing),
                    "match": int(match),
                }
            )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "id",
                "name",
                "mode_a",
                "mode_b",
                "sig_a",
                "sig_b",
                "missing",
                "match",
            ],
        )
        w.writeheader()
        w.writerows(rows)

    total = len(rows)
    ok = sum(int(x["match"]) for x in rows)
    missing = sum(int(x["missing"]) for x in rows)
    considered = total - missing
    print(f"Semantic equivalence: {ok}/{considered} rows match (missing={missing})")
    print(f"Wrote {args.out}")
    if args.strict and (ok != total or missing != 0):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
