#!/usr/bin/env python3
"""
EDA-style layout raster (black canvas, saturated layer colors) — similar to
KLayout / Xic physical views used in many ASIC papers.

This approximates a professional GDS viewer using gdstk + matplotlib. For
pad-ring labels (VDD, VSS, …) like mixed-signal papers, open the GDS in KLayout
with the SkyWater tech (.lyt) and annotate or screenshot there — this script
does not read LEF pin text automatically.

Usage:
  python scripts/render_layout_eda_style.py \\
    --gds ol2/runs/DENSITY_AGGRESSIVE/final/gds/xsc_top.gds \\
    --out paper/figures/xsc_layout_eda.png

  python scripts/render_layout_eda_style.py ... --axes --bg white \\
    --out paper/figures/xsc_layout_eda_axes.png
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
_DEFAULT_OUT = _REPO / "paper/figures/xsc_layout_eda.png"

# High-contrast stack on black (drawn in this order → upper metals on top).
# (layer, datatype): (hex color, alpha). α=1 for crisp “tool” look.
EDA_LAYER_STYLE: dict[tuple[int, int], tuple[str, float]] = {
    (64, 20): ("#3d3d3d", 1.0),  # li1 / lowest
    (65, 20): ("#00b4d8", 1.0),  # met1 — cyan
    (66, 20): ("#ffcc00", 1.0),  # met2 — gold
    (67, 20): ("#ff3366", 1.0),  # met3 — magenta/red
    (68, 20): ("#06d6a0", 1.0),  # met4 — teal/green
    (69, 20): ("#9d4edd", 1.0),  # met5 — violet
    (70, 20): ("#ff9500", 1.0),  # met6 / top routing accent
    # Approx. cut / outline datatypes often used in SKY130 exports
    (66, 44): ("#90e0ef", 0.95),
    (67, 44): ("#48cae4", 0.95),
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gds", type=Path, default=_DEFAULT_GDS)
    ap.add_argument("--out", type=Path, default=_DEFAULT_OUT)
    ap.add_argument("--dpi", type=int, default=600)
    ap.add_argument("--width-in", type=float, default=4.5)
    ap.add_argument(
        "--margin-um",
        type=float,
        default=0.0,
        help="Extra border in µm around bbox (0 = tight chip).",
    )
    ap.add_argument(
        "--axes",
        action="store_true",
        help="Draw µm axes; tick/label colors follow --bg.",
    )
    ap.add_argument(
        "--bg",
        choices=("black", "white"),
        default="black",
        help='Figure background (default black EDA canvas; use white for print / light-theme pages).',
    )
    ap.add_argument("--title", type=str, default="", help="Optional title (empty = none).")
    args = ap.parse_args()

    if not args.gds.is_file():
        print(f"Missing GDS: {args.gds}", file=sys.stderr)
        sys.exit(1)

    dark_canvas = args.bg == "black"
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans", "sans-serif"],
            "font.size": 9,
            "figure.facecolor": args.bg,
        }
    )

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
        if spec not in EDA_LAYER_STYLE:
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
    m = args.margin_um
    x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m
    pad = max(x1 - x0, y1 - y0) * 0.01

    h = args.width_in * (y1 - y0) / max(x1 - x0, 1e-9)
    fig, ax = plt.subplots(figsize=(args.width_in, h), dpi=120)

    ax.set_facecolor(args.bg)
    fig.patch.set_facecolor(args.bg)

    ax.set_aspect("equal")
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)

    fg = "white" if dark_canvas else "black"
    spine = "#666666" if dark_canvas else "#555555"
    if args.axes:
        ax.set_xlabel(r"$\mu$m", color=fg)
        ax.set_ylabel(r"$\mu$m", color=fg)
        ax.tick_params(colors=fg, which="both")
        for s in ax.spines.values():
            s.set_color(spine)
    else:
        ax.axis("off")

    if args.title:
        ax.set_title(args.title, color=fg, fontsize=10, pad=6)

    # Low polygon count first (under), high last (overlay)
    for spec in sorted(by_layer.keys(), key=lambda s: len(by_layer[s])):
        c, a = EDA_LAYER_STYLE[spec]
        pc = PolyCollection(
            by_layer[spec],
            facecolors=c,
            edgecolors="none",
            linewidths=0,
            alpha=a,
            rasterized=True,
        )
        ax.add_collection(pc)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        args.out,
        format="png",
        dpi=args.dpi,
        facecolor=args.bg,
        edgecolor="none",
        bbox_inches="tight",
        pad_inches=0.02 if not args.axes else 0.08,
    )
    pdf = args.out.with_suffix(".pdf")
    fig.savefig(
        pdf,
        format="pdf",
        facecolor=args.bg,
        edgecolor="none",
        bbox_inches="tight",
        pad_inches=0.02 if not args.axes else 0.08,
    )
    plt.close(fig)
    print(f"Wrote {args.out} ({args.dpi} dpi)", flush=True)
    print(f"Wrote {pdf}", flush=True)


if __name__ == "__main__":
    main()
