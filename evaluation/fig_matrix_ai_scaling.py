#!/usr/bin/env python3
"""
Plot AI-tier matrix speedups vs nominal inner-loop work (from benchmark structure).

Reads gem5/results/benchmark_matrix.csv (columns from run_benchmark_matrix.py).
Nominal "stream MAC slots" = product terms that execute STREAM_WORDS stochastic
word lanes each (see benchmark_matrix_gem5.c, STREAM_WORDS=8, OUTER_REPEAT=24).

Usage:
  python3 evaluation/fig_matrix_ai_scaling.py
  python3 evaluation/fig_matrix_ai_scaling.py --csv gem5/results/benchmark_matrix.csv
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_CSV_DEFAULT = _REPO / "gem5" / "results" / "benchmark_matrix.csv"
_OUT_DEFAULT = _REPO / "paper" / "figures" / "fig_matrix_ai_scaling.pdf"

# STREAM_WORDS=8, OUTER_REPEAT=24 in benchmark_matrix_gem5.c
_STREAM = 8
_REP = 24


def nominal_stream_mac_slots(name: str) -> int:
    """Count of inner (word-lane) MAC iterations for AI workloads."""
    if name == "fc_64":
        r = max(_REP // 2, 1)
        return r * 64 * 64 * _STREAM
    if name == "fc_128":
        r = max(_REP // 4, 1)
        return r * 128 * 128 * _STREAM
    if name == "conv_3x3_8":
        return _REP * 3 * 3 * 8 * _STREAM
    if name == "conv_3x3_16":
        r = max(_REP // 2, 1)
        return r * 3 * 3 * 16 * _STREAM
    if name == "cnn_mac_chain":
        per_r = 3 * 3 * 8 * _STREAM + _STREAM
        return _REP * per_r
    if name == "tiny_mlp":
        per_r = (8 * 8 + 4 * 8) * _STREAM
        return _REP * per_r
    if name == "tiny_cnn":
        per_r = 3 * 3 * 4 * _STREAM + 4 * 4 * _STREAM
        return _REP * per_r
    raise ValueError(name)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, default=_CSV_DEFAULT)
    ap.add_argument("-o", "--output", type=Path, default=_OUT_DEFAULT)
    args = ap.parse_args()

    try:
        import matplotlib.pyplot as plt
    except ImportError as e:
        raise SystemExit(
            "matplotlib is required: pip install matplotlib"
        ) from e

    rows = list(csv.DictReader(args.csv.open(encoding="utf-8")))
    ai = [r for r in rows if r["name"] in _ai_names()]
    if len(ai) != 7:
        raise SystemExit(f"expected 7 AI rows, got {len(ai)} (check {args.csv})")

    xs = [nominal_stream_mac_slots(r["name"]) for r in ai]
    y_sw = [float(r["base_cycles"]) / float(r["xsc_cycles"]) for r in ai]
    y_det = []
    for r in ai:
        raw = r.get("speedup_vs_det_mac") or ""
        if str(raw).strip() not in ("", "0", "0.0"):
            y_det.append(float(raw))
        else:
            y_det.append(float("nan"))

    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    ax.scatter(xs, y_sw, s=42, zorder=3, label=r"SW-SC / XSC")
    if not all(math.isnan(v) for v in y_det):
        ax.scatter(xs, y_det, s=42, marker="s", zorder=3, label=r"det-MAC / XSC")

    for r, x, y in zip(ai, xs, y_sw):
        ax.annotate(
            r["name"].replace("_", ""),
            (x, y),
            textcoords="offset points",
            xytext=(4, 3),
            fontsize=7,
            alpha=0.85,
        )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Nominal stream MAC slots ($\\approx$ trip count $\\times$ 8 lanes)")
    ax.set_ylabel("Speedup (cycle ratio)")
    ax.set_title("AI-tier matrix: speedup vs workload scale")
    ax.grid(True, which="both", linestyle=":", alpha=0.5)
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, bbox_inches="tight")
    print(f"Wrote {args.output}")


def _ai_names() -> frozenset[str]:
    return frozenset(
        {
            "fc_64",
            "fc_128",
            "conv_3x3_8",
            "conv_3x3_16",
            "cnn_mac_chain",
            "tiny_mlp",
            "tiny_cnn",
        }
    )


if __name__ == "__main__":
    main()
