#!/usr/bin/env python3
"""
Publication-quality layout raster (SKY130 / OpenLane GDS).

Optimized for IEEE-style print: muted metal stack, clear µm axes, high DPI.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

import gdstk
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

_SCRIPT = Path(__file__).resolve()
_REPO = _SCRIPT.parents[1]
_DEFAULT_GDS = _REPO / "ol2/runs/DENSITY_AGGRESSIVE/final/gds/xsc_top.gds"
_DEFAULT_OUT = _REPO / "paper/figures/xsc_layout_paper.png"

# Muted “micrograph” palette: reads well in grayscale + color print.
PAPER_LAYER_STYLE: dict[tuple[int, int], tuple[str, float]] = {
    (64, 20): ("#e8eaed", 0.55),  # lowest
    (65, 20): ("#c5cad3", 0.58),
    (66, 20): ("#9aa3b2", 0.60),
    (67, 20): ("#5c6d8a", 0.68),
    (68, 20): ("#4a6fa5", 0.72),
    (69, 20): ("#7eb8da", 0.55),
    (70, 20): ("#b8433a", 0.45),  # sparse top metal accent
    (66, 44): ("#8fd4c1", 0.35),
    (67, 44): ("#6b9aa0", 0.32),
}


def apply_paper_mplstyle() -> None:
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif", "Nimbus Roman", "serif"],
            "font.size": 9,
            "axes.labelsize": 10,
            "axes.titlesize": 11,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "axes.linewidth": 0.8,
            "axes.facecolor": "#fafafa",
            "figure.facecolor": "white",
            "savefig.dpi": 300,
            "savefig.pad_inches": 0.03,
            "savefig.bbox": "tight",
        }
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gds", type=Path, default=_DEFAULT_GDS)
    ap.add_argument("--out", type=Path, default=_DEFAULT_OUT)
    ap.add_argument("--dpi", type=int, default=600, help="Raster DPI (600 for IEEE print).")
    ap.add_argument(
        "--width-in",
        type=float,
        default=3.45,
        help="Figure width in inches (IEEE single column ~3.5).",
    )
    ap.add_argument("--no-title", action="store_true", help="Omit title (caption carries text).")
    ap.add_argument(
        "--subtitle",
        type=str,
        default="",
        help="Optional short subtitle under title.",
    )
    args = ap.parse_args()

    if not args.gds.is_file():
        print(f"Missing GDS: {args.gds}", file=sys.stderr)
        sys.exit(1)

    apply_paper_mplstyle()

    print(f"Reading {args.gds} …", flush=True)
    lib = gdstk.read_gds(str(args.gds))
    tops = lib.top_level()
    if not tops:
        print("No top-level cell.", file=sys.stderr)
        sys.exit(1)
    cell = tops[0]
    flat = cell.flatten()

    by_layer: dict[tuple[int, int], list] = defaultdict(list)
    for p in flat.polygons:
        spec = (p.layer, p.datatype)
        if spec not in PAPER_LAYER_STYLE:
            continue
        pts = p.points
        if len(pts) < 3:
            continue
        by_layer[spec].append(pts)

    bbox = cell.bounding_box()
    if bbox is None:
        print("Empty bounding box.", file=sys.stderr)
        sys.exit(1)
    (x0, y0), (x1, y1) = bbox
    pad = max(x1 - x0, y1 - y0) * 0.015
    height_in = args.width_in * (y1 - y0) / max(x1 - x0, 1e-9)

    fig, ax = plt.subplots(figsize=(args.width_in, height_in), dpi=150)
    ax.set_aspect("equal")
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
    ax.set_xlabel(r"Position ($\mu$m)")
    ax.set_ylabel(r"Position ($\mu$m)")

    if not args.no_title:
        ax.set_title(
            f"{cell.name} — SKY130 HD (post-route)",
            fontweight="normal",
            pad=6,
        )
        if args.subtitle:
            ax.text(
                0.5,
                1.02,
                args.subtitle,
                transform=ax.transAxes,
                ha="center",
                fontsize=8,
                style="italic",
                color="#444444",
            )

    for spine in ax.spines.values():
        spine.set_color("#333333")
        spine.set_linewidth(0.6)

    ax.tick_params(axis="both", which="major", length=3, width=0.6, colors="#222222")

    for spec in sorted(by_layer.keys(), key=lambda s: len(by_layer[s])):
        color, alpha = PAPER_LAYER_STYLE[spec]
        pc = PolyCollection(
            by_layer[spec],
            facecolors=color,
            edgecolors="none",
            linewidths=0,
            alpha=alpha,
            rasterized=True,
        )
        ax.add_collection(pc)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        args.out,
        format="png",
        dpi=args.dpi,
        facecolor="white",
        edgecolor="none",
        bbox_inches="tight",
        pad_inches=0.04,
    )
    pdf = args.out.with_suffix(".pdf")
    fig.savefig(
        pdf,
        format="pdf",
        facecolor="white",
        edgecolor="none",
        bbox_inches="tight",
        pad_inches=0.04,
    )
    plt.close(fig)
    print(f"Wrote {args.out} ({args.dpi} dpi)", flush=True)
    print(f"Wrote {pdf}", flush=True)


if __name__ == "__main__":
    main()
