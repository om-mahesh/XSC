#!/usr/bin/env python3
"""Raster the OpenLane final GDS for figures (SKY130 xsc_top)."""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
_DEFAULT_GDS = _SCRIPT.parents[1] / "ol2/runs/RUN_2026-04-05_20-14-45/final/gds/xsc_top.gds"
_DEFAULT_OUT = _SCRIPT.parents[1] / "paper/figures/xsc_top_layout.png"

import gdstk

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection


# Dominant routing / metal layers in this cell (layer, datatype) from histogram.
# Colors chosen for contrast; not an official SKY130 color table.
LAYER_STYLE: dict[tuple[int, int], tuple[str, float]] = {
    (67, 20): ("#1d3557", 1.0),  # lower interconnect / met*
    (68, 20): ("#457b9d", 1.0),
    (69, 20): ("#a8dadc", 1.0),
    (70, 20): ("#e63946", 0.75),
    (66, 20): ("#6c757d", 0.35),
    (65, 20): ("#adb5bd", 0.3),
    (64, 20): ("#dee2e6", 0.25),
    (67, 44): ("#264653", 0.4),
    (66, 44): ("#2a9d8f", 0.35),
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gds", type=Path, default=_DEFAULT_GDS)
    ap.add_argument("--out", type=Path, default=_DEFAULT_OUT)
    ap.add_argument("--dpi", type=int, default=400)
    ap.add_argument("--width-in", type=float, default=3.5)
    args = ap.parse_args()

    if not args.gds.is_file():
        print(f"Missing GDS: {args.gds}", file=sys.stderr)
        sys.exit(1)

    print(f"Reading {args.gds} …", flush=True)
    lib = gdstk.read_gds(str(args.gds))
    tops = lib.top_level()
    if not tops:
        print("No top-level cell.", file=sys.stderr)
        sys.exit(1)
    cell = tops[0]
    print(f"Flattening {cell.name} …", flush=True)
    flat = cell.flatten()

    by_layer: dict[tuple[int, int], list] = defaultdict(list)
    for p in flat.polygons:
        spec = (p.layer, p.datatype)
        if spec not in LAYER_STYLE:
            continue
        pts = p.points
        if len(pts) < 3:
            continue
        by_layer[spec].append(pts)

    print("Layer polygon counts (selected):", flush=True)
    for spec in sorted(by_layer.keys(), key=lambda s: -len(by_layer[s])):
        print(f"  {spec}: {len(by_layer[spec])}", flush=True)

    bbox = cell.bounding_box()
    if bbox is None:
        print("Empty bounding box.", file=sys.stderr)
        sys.exit(1)
    (x0, y0), (x1, y1) = bbox
    pad = max(x1 - x0, y1 - y0) * 0.02

    # Taller than wide → use physical aspect
    height = args.width_in * (y1 - y0) / (x1 - x0)

    fig, ax = plt.subplots(
        figsize=(args.width_in, height),
        dpi=args.dpi,
        constrained_layout=False,
    )
    ax.set_aspect("equal")
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
    ax.set_xlabel(r"$\mu$m")
    ax.set_ylabel(r"$\mu$m")
    ax.set_title(f"Routed layout: {cell.name} (SKY130, OpenLane final GDS)")

    # Draw smaller count / background layers first
    for spec in sorted(by_layer.keys(), key=lambda s: len(by_layer[s])):
        color, alpha = LAYER_STYLE[spec]
        verts = by_layer[spec]
        pc = PolyCollection(
            verts,
            facecolors=color,
            edgecolors="none",
            linewidths=0,
            alpha=alpha,
            rasterized=True,
        )
        ax.add_collection(pc)

    ax.autoscale_view()
    fig.savefig(args.out, format="png", bbox_inches="tight", pad_inches=0.02)
    pdf = args.out.with_suffix(".pdf")
    fig.savefig(pdf, format="pdf", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print(f"Wrote {args.out}", flush=True)
    print(f"Wrote {pdf}", flush=True)


if __name__ == "__main__":
    main()
