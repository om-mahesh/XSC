#!/usr/bin/env python3
"""Generate TeX macros for precision ablation and Sobol baseline metrics."""
from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
PREC_CSV = ROOT / "results" / "estimator_precision_ablation.csv"
PREC_SYNTH_CSV = ROOT / "results" / "estimator_precision_synth.csv"
HW_CSV = ROOT / "results" / "hw_cost" / "block_breakdown.csv"
TASK_CSV = ROOT / "results" / "task" / "uci_har_metrics.csv"
OUT_TEX = ROOT / "paper" / "phase_extra_metrics.tex"


def main() -> None:
    q10_agree = q8_agree = 0.0
    q10_mae = q8_mae = 0.0
    with PREC_CSV.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["format"] == "Q1.10":
                q10_agree = float(r["threshold_agreement"])
                q10_mae = float(r["mae_vs_q1_14"])
            if r["format"] == "Q1.8":
                q8_agree = float(r["threshold_agreement"])
                q8_mae = float(r["mae_vs_q1_14"])

    q14_area = q10_area = q8_area = 0.0
    if PREC_SYNTH_CSV.exists():
        with PREC_SYNTH_CSV.open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                area = float(r.get("area_um2") or 0.0)
                if r["format"] == "Q1.14":
                    q14_area = area
                elif r["format"] == "Q1.10":
                    q10_area = area
                elif r["format"] == "Q1.8":
                    q8_area = area

    hw = {}
    if HW_CSV.exists():
        with HW_CSV.open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                hw[r["block"]] = float(r.get("ge_est") or 0.0)

    acc = {}
    with TASK_CSV.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["task"] != "uci_har":
                continue
            bits = int(r["bits"])
            pol = r["policy"]
            acc[(bits, pol)] = float(r["accuracy"])

    lines = [
        f"\\providecommand{{\\GFQTenAgreePct}}{{{100.0 * q10_agree:.2f}}}",
        f"\\providecommand{{\\GFQEightAgreePct}}{{{100.0 * q8_agree:.2f}}}",
        f"\\providecommand{{\\GFQTenMae}}{{{q10_mae:.6f}}}",
        f"\\providecommand{{\\GFQEightMae}}{{{q8_mae:.6f}}}",
        f"\\providecommand{{\\GFQTenAreaDeltaPct}}{{{(100.0 * (q10_area - q14_area) / q14_area) if q14_area else 0.0:.2f}}}",
        f"\\providecommand{{\\GFQEightAreaDeltaPct}}{{{(100.0 * (q8_area - q14_area) / q14_area) if q14_area else 0.0:.2f}}}",
        f"\\providecommand{{\\GFHWSngGE}}{{{hw.get('sng_unit', 0.0):.1f}}}",
        f"\\providecommand{{\\GFHWSccGE}}{{{hw.get('scc_monitor_q14', 0.0):.1f}}}",
        f"\\providecommand{{\\GFHWSdotGE}}{{{hw.get('scdot_unit', 0.0):.1f}}}",
        f"\\providecommand{{\\GFHWSwtGE}}{{{hw.get('scwt_reg', 0.0):.1f}}}",
        f"\\providecommand{{\\GFHWXscTopGE}}{{{hw.get('xsc_top', 0.0):.1f}}}",
        f"\\providecommand{{\\GFHWXscHiddenGE}}{{{hw.get('xsc_top_hidden', 0.0):.1f}}}",
        f"\\providecommand{{\\GFHWPicoGE}}{{{hw.get('picorv32_core', 0.0):.1f}}}",
        f"\\providecommand{{\\GFUHARSobol64Acc}}{{{100.0 * acc.get((64, 'sobol'), 0.0):.1f}}}",
        f"\\providecommand{{\\GFUHARXSC64Acc}}{{{100.0 * acc.get((64, 'xsc'), 0.0):.1f}}}",
        f"\\providecommand{{\\GFUHARHidden64Acc}}{{{100.0 * acc.get((64, 'hidden'), 0.0):.1f}}}",
        "",
    ]
    OUT_TEX.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT_TEX}")


if __name__ == "__main__":
    main()
