#!/usr/bin/env python3
"""Summarize hidden-policy baseline comparisons from matrix CSV."""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path


def to_float(v: str) -> float | None:
    try:
        if v == "":
            return None
        return float(v)
    except Exception:
        return None


def geomean(vals: list[float]) -> float:
    vals = [v for v in vals if v > 0]
    if not vals:
        return float("nan")
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in-csv", type=Path, required=True)
    ap.add_argument("--out-csv", type=Path, required=True)
    ap.add_argument("--out-tex", type=Path, required=True)
    args = ap.parse_args()

    rows = []
    with args.in_csv.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            xsc = to_float(row.get("xsc_cycles", ""))
            hidden = to_float(row.get("base_hidden_cycles", ""))
            if xsc is None or hidden is None or xsc <= 0 or hidden <= 0:
                continue
            rows.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "xsc_cycles": int(xsc),
                    "hidden_cycles": int(hidden),
                    "hidden_over_xsc": hidden / xsc,
                }
            )

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["id"])
        w.writeheader()
        w.writerows(rows)

    ratios_all = [float(r["hidden_over_xsc"]) for r in rows]
    ratios_ai = [float(r["hidden_over_xsc"]) for r in rows if int(r["id"]) >= 17]
    g = geomean(ratios_all) if rows else float("nan")
    g_ai = geomean(ratios_ai) if ratios_ai else float("nan")
    xsc_better = sum(1 for r in rows if float(r["hidden_over_xsc"]) > 1.0)
    hidden_better = sum(1 for r in rows if float(r["hidden_over_xsc"]) < 1.0)
    xsc_better_ai = sum(1 for r in rows if int(r["id"]) >= 17 and float(r["hidden_over_xsc"]) > 1.0)
    hidden_better_ai = sum(1 for r in rows if int(r["id"]) >= 17 and float(r["hidden_over_xsc"]) < 1.0)
    args.out_tex.write_text(
        "\n".join(
            [
                f"\\providecommand{{\\GFHiddenRows}}{{{len(rows)}}}",
                f"\\providecommand{{\\GFHiddenGeoVsXSC}}{{{g:.2f}}}",
                f"\\providecommand{{\\GFHiddenXSCBetter}}{{{xsc_better}}}",
                f"\\providecommand{{\\GFHiddenHiddenBetter}}{{{hidden_better}}}",
                f"\\providecommand{{\\GFHiddenAIRows}}{{{len(ratios_ai)}}}",
                f"\\providecommand{{\\GFHiddenAIGeoVsXSC}}{{{g_ai:.2f}}}",
                f"\\providecommand{{\\GFHiddenAIXSCBetter}}{{{xsc_better_ai}}}",
                f"\\providecommand{{\\GFHiddenAIHiddenBetter}}{{{hidden_better_ai}}}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"Wrote {args.out_csv}")
    print(f"Wrote {args.out_tex}")


if __name__ == "__main__":
    main()
