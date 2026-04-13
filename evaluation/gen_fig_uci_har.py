#!/usr/bin/env python3
"""
Generate publication-quality UCI-HAR accuracy-vs-N figure.

Reads results/task/uci_har_metrics.csv (columns: task, bits, policy, n_test,
accuracy, macro_f1, runtime_s).

Outputs:
  evaluation/fig_uci_har.pdf
  evaluation/fig_uci_har.png
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

# ── paths ──────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
CSV_IN = ROOT / "results" / "task" / "uci_har_metrics.csv"
OUT_PDF = Path(__file__).resolve().parent / "fig_uci_har.pdf"
OUT_PNG = Path(__file__).resolve().parent / "fig_uci_har.png"

# ── policy display config ───────────────────────────────────────────────────
# Order controls legend order; Sobol goes last as it is the upper bound.
POLICIES = {
    "deterministic": dict(
        label="Deterministic",
        color="#222222",
        ls="-",
        marker="s",
        lw=1.4,
        ms=5.5,
        zorder=5,
    ),
    "fixed": dict(
        label="Fixed stochastic",
        color="#555555",
        ls="-",
        marker="o",
        lw=1.4,
        ms=5.0,
        zorder=4,
    ),
    "hidden": dict(
        label="Hidden-policy",
        color="#1f77b4",
        ls="-",
        marker="^",
        lw=1.4,
        ms=5.5,
        zorder=6,
    ),
    "xsc": dict(
        label="XSC closed-loop",
        color="#d62728",
        ls="-",
        marker="D",
        lw=1.4,
        ms=5.0,
        zorder=7,
    ),
    "sobol": dict(
        label=r"Sobol (upper bound$^\dagger$)",
        color="#888888",
        ls="--",
        marker="x",
        lw=1.2,
        ms=6.0,
        zorder=3,
        mew=1.6,
    ),
}


def load_data(path: Path) -> dict[str, dict[int, float]]:
    """Returns {policy_key: {n_bits: accuracy_pct}}."""
    data: dict[str, dict[int, float]] = {p: {} for p in POLICIES}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("task") != "uci_har":
                continue
            pol = row["policy"].strip().lower()
            if pol not in POLICIES:
                continue
            n = int(row["bits"])
            acc = float(row["accuracy"]) * 100.0  # fraction → percent
            data[pol][n] = acc
    return data


def make_figure(data: dict[str, dict[int, float]]) -> None:
    # All N values present across any policy
    all_n = sorted({n for pol_data in data.values() for n in pol_data})
    if not all_n:
        print("ERROR: no data rows found — check CSV path and task=uci_har rows")
        sys.exit(1)

    # Figure geometry: single-column IEEE ≈ 3.3 × 2.5 in
    fig, ax = plt.subplots(figsize=(3.4, 2.55))

    for pol_key, cfg in POLICIES.items():
        pol_data = data[pol_key]
        if not pol_data:
            print(f"  WARNING: no data for policy '{pol_key}' — skipping")
            continue
        ns = sorted(pol_data.keys())
        accs = [pol_data[n] for n in ns]
        kw = {k: v for k, v in cfg.items() if k not in ("label",)}
        ax.plot(ns, accs, label=cfg["label"], **kw)

    # Axes
    ax.set_xlabel("Bit budget $N$ (bits/MAC)", fontsize=8.5)
    ax.set_ylabel("Top-1 accuracy (%)", fontsize=8.5)
    ax.tick_params(axis="both", labelsize=8)
    ax.set_xticks(all_n)
    ax.yaxis.set_minor_locator(ticker.MultipleLocator(5))
    ax.grid(True, which="major", ls=":", lw=0.6, alpha=0.6)
    ax.grid(True, which="minor", ls=":", lw=0.3, alpha=0.3)

    # Clip y-axis to a sensible range
    min_acc = min(v for d in data.values() for v in d.values())
    max_acc = max(v for d in data.values() for v in d.values())
    ax.set_ylim(max(0, min_acc - 7), min(100, max_acc + 6))

    # Legend — place outside to avoid cluttering; inside top-left is fine here
    leg = ax.legend(
        fontsize=6.5,
        loc="upper left",
        framealpha=0.92,
        edgecolor="#cccccc",
        handlelength=2.2,
        labelspacing=0.25,
        borderpad=0.4,
    )

    # Footnote annotation for Sobol upper-bound marker
    fig.text(
        0.01,
        0.005,
        r"$^\dagger$Sobol runtime >15 s/eval (N=32); not hardware-cost-matched.",
        fontsize=5.5,
        color="#555555",
        va="bottom",
    )

    plt.tight_layout(rect=[0, 0.035, 1, 1])

    fig.savefig(OUT_PDF, format="pdf", bbox_inches="tight")
    fig.savefig(OUT_PNG, format="png", dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Wrote {OUT_PDF}")
    print(f"Wrote {OUT_PNG}")


if __name__ == "__main__":
    if not CSV_IN.exists():
        print(f"ERROR: CSV not found at {CSV_IN}")
        sys.exit(1)
    data = load_data(CSV_IN)
    make_figure(data)
