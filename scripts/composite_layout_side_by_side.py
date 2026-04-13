#!/usr/bin/env python3
"""
Place two raster layout images side by side with matching row height (no skew),
white background, upright (origin top-left). Panel widths follow each image's
aspect ratio so layouts are not stretched.

Example:
  python scripts/composite_layout_side_by_side.py \\
    --left paper/figures/xsc_layout_eda_axes.png \\
    --right paper/figures/xsc_layout_gallery/07_hier_blocks_by_net_zoom_notitle.png \\
    --out paper/figures/xsc_layout_eda_axes_and_blocks_zoom.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib.image as mpimg
import matplotlib.pyplot as plt


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--left", type=Path, required=True)
    ap.add_argument("--right", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument(
        "--height-in",
        type=float,
        default=3.55,
        help="Figure height in inches (both panels share this height).",
    )
    ap.add_argument(
        "--dpi",
        type=int,
        default=400,
        help="PNG DPI (PDF also written).",
    )
    ap.add_argument(
        "--labels",
        action="store_true",
        help="Draw small (a) (b) panel labels (paper style).",
    )
    args = ap.parse_args()

    for p in (args.left, args.right):
        if not p.is_file():
            print(f"Missing: {p}", file=sys.stderr)
            sys.exit(1)

    im_l = mpimg.imread(args.left)
    im_r = mpimg.imread(args.right)
    h1, w1 = im_l.shape[0], im_l.shape[1]
    h2, w2 = im_r.shape[0], im_r.shape[1]
    ar1 = w1 / h1
    ar2 = w2 / h2

    # Gap as a fraction of combined logical width (same units as ar).
    gap_ar = 0.035 * (ar1 + ar2)
    total_ar = ar1 + gap_ar + ar2

    fig_w = args.height_in * total_ar
    fig_h = args.height_in
    fig = plt.figure(figsize=(fig_w, fig_h), facecolor="white", dpi=120)

    x1 = ar1 / total_ar
    gap = gap_ar / total_ar
    x2 = x1 + gap
    ax_left = fig.add_axes([0.0, 0.0, x1, 1.0])
    ax_right = fig.add_axes([x2, 0.0, ar2 / total_ar, 1.0])

    ax_left.imshow(im_l, origin="upper", aspect="auto")
    ax_left.set_axis_off()
    ax_right.imshow(im_r, origin="upper", aspect="auto")
    ax_right.set_axis_off()

    if args.labels:
        fig.text(
            0.01,
            0.97,
            "(a)",
            fontsize=10,
            fontweight="bold",
            va="top",
            ha="left",
            color="black",
        )
        fig.text(
            x2 + 0.01,
            0.97,
            "(b)",
            fontsize=10,
            fontweight="bold",
            va="top",
            ha="left",
            color="black",
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        args.out,
        dpi=args.dpi,
        facecolor="white",
        edgecolor="none",
        bbox_inches="tight",
        pad_inches=0.03,
    )
    pdf = args.out.with_suffix(".pdf")
    fig.savefig(
        pdf,
        facecolor="white",
        edgecolor="none",
        bbox_inches="tight",
        pad_inches=0.03,
    )
    plt.close(fig)
    print(f"Wrote {args.out}", flush=True)
    print(f"Wrote {pdf}", flush=True)


if __name__ == "__main__":
    main()
