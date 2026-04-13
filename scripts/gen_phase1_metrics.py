#!/usr/bin/env python3
"""Compute fair-baseline metrics from merged WSL matrix CSV."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
IN_CSV = ROOT / "gem5" / "results" / "benchmark_matrix_v2_wsl_full.csv"
OUT_JSON = ROOT / "results" / "phase1_metrics.json"
OUT_TEX = ROOT / "paper" / "phase1_metrics.tex"


def to_f(v: str) -> float | None:
    try:
        if v == "":
            return None
        return float(v)
    except Exception:
        return None


def geomean(vals: list[float]) -> float:
    if not vals:
        return float("nan")
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


def main() -> None:
    rows = []
    with IN_CSV.open(newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            rows.append(row)

    ref_vs_xsc = []
    opt_vs_xsc = []
    ref_vs_opt = []
    for row in rows:
        ref = to_f(row.get("base_ref_cycles", ""))
        opt = to_f(row.get("base_opt_cycles", ""))
        xsc = to_f(row.get("xsc_cycles", ""))
        if ref and xsc and ref > 0 and xsc > 0:
            ref_vs_xsc.append(ref / xsc)
        if opt and xsc and opt > 0 and xsc > 0:
            opt_vs_xsc.append(opt / xsc)
        if ref and opt and ref > 0 and opt > 0:
            ref_vs_opt.append(ref / opt)

    better_opt = sum(1 for v in ref_vs_opt if v > 1.0)
    worse_opt = sum(1 for v in ref_vs_opt if v < 1.0)

    payload = {
        "n_rows": len(rows),
        "geo_ref_vs_xsc": geomean(ref_vs_xsc),
        "geo_opt_vs_xsc": geomean(opt_vs_xsc),
        "geo_ref_vs_opt": geomean(ref_vs_opt),
        "opt_better_count": better_opt,
        "opt_worse_count": worse_opt,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    OUT_TEX.write_text(
        "\n".join(
            [
                f"\\providecommand{{\\GFWSLRows}}{{{payload['n_rows']}}}",
                f"\\providecommand{{\\GFWSLGeoRefVsXSC}}{{{payload['geo_ref_vs_xsc']:.2f}}}",
                f"\\providecommand{{\\GFWSLGeoOptVsXSC}}{{{payload['geo_opt_vs_xsc']:.2f}}}",
                f"\\providecommand{{\\GFWSLGeoRefVsOpt}}{{{payload['geo_ref_vs_opt']:.2f}}}",
                f"\\providecommand{{\\GFWSLOptBetter}}{{{payload['opt_better_count']}}}",
                f"\\providecommand{{\\GFWSLOptWorse}}{{{payload['opt_worse_count']}}}",
                "",
            ]
        ),
        encoding="utf-8",
    )

    print(f"Wrote {OUT_JSON}")
    print(f"Wrote {OUT_TEX}")


if __name__ == "__main__":
    main()
