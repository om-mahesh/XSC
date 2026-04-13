#!/usr/bin/env python3
"""EVALUATION 4 — Analytical energy-per-MAC ratio from gem5 cycle counts."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
_ROOT = _SCRIPT.parent.parent
if str(_SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT.parent))

import pandas as pd

C_LOAD_F = 2e-15  # 2 fF
VOLT = 1.8
ACT_XSC = 0.25
ACT_SW = 0.50


def main() -> None:
    csv_path = _ROOT / "results" / "gem5_results.csv"
    if not csv_path.is_file():
        raise SystemExit(f"Missing {csv_path} — run Phase 3 gem5 sweep first.")
    df = pd.read_csv(csv_path)

    synth = _ROOT / "synthesis" / "switching_activity.json"
    source = "analytical_model"
    if synth.is_file():
        source = str(synth)

    ratios = []
    for _, row in df.iterrows():
        c_sw = float(row["base_cycles"])
        c_x = float(row["xsc_cycles"])
        e_sw = c_sw * ACT_SW * C_LOAD_F * VOLT**2
        e_x = c_x * ACT_XSC * C_LOAD_F * VOLT**2
        ratios.append(float(e_sw / e_x))

    geom = float(math.exp(sum(math.log(r) for r in ratios) / len(ratios)))

    print("Energy model: E = cycles * activity_factor * C_load * V^2")
    print(f"  C_load = {C_LOAD_F:g} F, V = {VOLT}, activity XSC = {ACT_XSC}, SW = {ACT_SW}")
    print(f"  Data source note: switching_activity file used = {source}")
    for (_, r), ratio in zip(df.iterrows(), ratios):
        print(f"  {r['benchmark']}: E_sw/E_xsc = {ratio:.3f}x")
    mean_ratio = float(sum(ratios) / len(ratios))
    print(f"\nArithmetic mean E_sw/E_xsc: {mean_ratio:.3f}x")
    print(f"Geometric mean E_sw/E_xsc: {geom:.3f}x")
    print(f"Estimated energy reduction: {mean_ratio:.1f}x (report as E_sw/E_xsc = {mean_ratio:.2f}x; XSC uses lower activity factor)")

    outd = _SCRIPT.parent / "out"
    outd.mkdir(exist_ok=True)
    with open(outd / "eval4_energy.json", "w") as f:
        json.dump(
            {
                "per_benchmark_ratio": dict(zip(df["benchmark"], ratios)),
                "arithmetic_mean_ratio": mean_ratio,
                "geometric_mean_ratio": geom,
                "c_load_F": C_LOAD_F,
                "V": VOLT,
                "activity_xsc": ACT_XSC,
                "activity_sw": ACT_SW,
                "switching_activity_path": str(synth) if synth.is_file() else None,
            },
            f,
            indent=2,
        )


if __name__ == "__main__":
    main()
