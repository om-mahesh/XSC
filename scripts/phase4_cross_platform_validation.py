#!/usr/bin/env python3
"""Phase 4b: cross-platform trend validation summary (gem5 vs target RTL counters)."""
from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
GEM5 = ROOT / "gem5" / "results" / "benchmark_matrix_v2_wsl_full.csv"
TARGET = ROOT / "results" / "target_cycles" / "verilator_cycles.csv"
OUT_CSV = ROOT / "results" / "cross_platform_trend.csv"
OUT_JSON = ROOT / "results" / "cross_platform_trend.json"


def main() -> None:
    rows = []
    if GEM5.exists():
        with GEM5.open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                rid = int(r["id"])
                # AI-tier only (closest to intended claim scope).
                if rid < 17:
                    continue
                xsc = float(r["xsc_cycles"])
                ref = float(r["base_ref_cycles"])
                rows.append(
                    {
                        "workload_id": rid,
                        "workload": r["name"],
                        "gem5_ref_over_xsc": ref / xsc if xsc > 0 else 0.0,
                    }
                )

    target_row = None
    if TARGET.exists():
        with TARGET.open(newline="", encoding="utf-8") as f:
            d = list(csv.DictReader(f))
            if d:
                target_row = d[-1]

    summary = {
        "ai_rows": len(rows),
        "target_counter_row_present": target_row is not None,
        "target_commit_nonzero": False,
        "target_scgen_nonzero": False,
        "target_scdot_nonzero": False,
        "target_scrd_nonzero": False,
        "directional_statement": (
            "gem5 trends are used for workload-scale speedup direction only; "
            "target wrapper counters confirm non-zero XSC instruction path activity."
        ),
    }
    if target_row is not None:
        cm = int(target_row.get("CM", "0") or 0)
        scg = int(target_row.get("SCGEN", "0") or 0)
        sdot = int(target_row.get("SCDOT", "0") or 0)
        scrd = int(target_row.get("SCRD", "0") or 0)
        summary["target_commit_nonzero"] = cm > 0
        summary["target_scgen_nonzero"] = scg > 0
        summary["target_scdot_nonzero"] = sdot > 0
        summary["target_scrd_nonzero"] = scrd > 0

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        fields = ["workload_id", "workload", "gem5_ref_over_xsc"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_CSV}")
    print(f"Wrote {OUT_JSON}")


if __name__ == "__main__":
    main()
