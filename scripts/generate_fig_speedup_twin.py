#!/usr/bin/env python3
"""Twin-axis speedup + instruction-reduction bar chart from gem5 xsc_perf.csv."""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

_REPO = Path(__file__).resolve().parents[1]
_OUT_DIR = _REPO / "paper" / "figures"
_CSV = _REPO / "gem5" / "results" / "xsc_perf.csv"


def main() -> None:
    if not _CSV.is_file():
        raise SystemExit(f"Missing {_CSV} — run gem5/run_benchmarks.py first")
    rows = {r["benchmark"]: r for r in csv.DictReader(_CSV.open())}
    order = ["FIR-16", "Sigmoid", "CNN-MAC"]
    benchmarks = ["FIR-16", "Sigmoid", "CNN-MAC"]
    speedup = []
    inst_red = []
    for bn in order:
        r = rows[bn]
        bc, xc = int(float(r["base_cycles"])), int(float(r["xsc_cycles"]))
        bi, xi = int(float(r["base_insts"])), int(float(r["xsc_insts"]))
        speedup.append(bc / xc if xc else 0.0)
        inst_red.append((1.0 - xi / bi) * 100 if bi else 0.0)

    mean_sp = sum(speedup) / len(speedup)

    x = np.arange(len(benchmarks))
    w = 0.32

    fig, ax1 = plt.subplots(figsize=(3.5, 2.5))
    ax2 = ax1.twinx()

    b1 = ax1.bar(x - w / 2, speedup, w, color="#333333", zorder=3)
    b2 = ax2.bar(
        x + w / 2,
        inst_red,
        w,
        color="white",
        edgecolor="black",
        linewidth=0.8,
        hatch="////",
        zorder=3,
    )

    ax1.axhline(1.0, color="gray", ls="--", lw=0.7, zorder=2)
    ax1.text(2.52, 1.03, "SW-SC", fontsize=6.5, color="gray")
    ax1.axhline(mean_sp, color="#333333", ls=":", lw=0.8, zorder=2)
    ax1.text(-0.45, mean_sp + 0.04, f"avg. {mean_sp:.2f}×", fontsize=6.5, color="#333333")

    for bar, val in zip(b1, speedup):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.04,
            f"{val:.2f}×",
            ha="center",
            va="bottom",
            fontsize=7,
        )
    for bar, val in zip(b2, inst_red):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.8,
            f"{val:.1f}%",
            ha="center",
            va="bottom",
            fontsize=7,
        )

    ax1.set_ylabel("Speedup over SW-SC (×)", fontsize=8)
    ax2.set_ylabel("Instruction reduction (\\%)", fontsize=8)
    ax1.set_xticks(x)
    ax1.set_xticklabels(benchmarks, fontsize=8)
    ax1.set_ylim(0, 3.5)
    ax2.set_ylim(0, 110)
    ax1.tick_params(labelsize=7)
    ax2.tick_params(labelsize=7)
    ax1.grid(axis="y", alpha=0.2, zorder=1)

    handles = [
        Patch(facecolor="#333333", edgecolor="#333333", label="Speedup (×)"),
        Patch(facecolor="white", edgecolor="black", hatch="////", label="Inst.\\ reduction (\\%)"),
    ]
    ax1.legend(
        handles=handles,
        fontsize=7,
        loc="upper left",
        framealpha=1.0,
        edgecolor="black",
        borderpad=0.4,
    )

    for sp in ax1.spines.values():
        sp.set_linewidth(0.6)
    for sp in ax2.spines.values():
        sp.set_linewidth(0.6)

    plt.tight_layout(pad=0.4)
    _OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_pdf = _OUT_DIR / "fig_speedup.pdf"
    out_png = _OUT_DIR / "fig_speedup.png"
    fig.savefig(out_pdf, format="pdf", dpi=600, bbox_inches="tight")
    fig.savefig(out_png, format="png", dpi=600, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {out_pdf}", flush=True)
    print(f"Wrote {out_png}", flush=True)


if __name__ == "__main__":
    main()
