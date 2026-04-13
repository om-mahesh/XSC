#!/usr/bin/env python3
"""
Raster GDS with SKY130 KLayout-style layer colors (from sky130.lyp) + optional
DEF pin names (matplotlib overlay). For pixel-perfect PDK rendering, also use
KLayout with the official tech package (see --help footer).

Examples:
  python scripts/render_layout_sky130_pdk.py \\
    --gds ol2/runs/DENSITY_AGGRESSIVE/final/gds/xsc_top.gds \\
    --def ol2/runs/DENSITY_AGGRESSIVE/final/def/xsc_top.def \\
    --out paper/figures/xsc_layout_sky130_pins.png --pins key

  python scripts/render_layout_sky130_pdk.py ... --pins all \\
    --pins-regex '^pcpi_(valid|ready|wait|wr)$'

  python scripts/render_layout_sky130_pdk.py ... --pins none \\
    --pins-regex '^(VPWR|VGND|clk|rst_n)$'
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

import gdstk
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib import patheffects

from sky130_pdk_colors import SKY130_GDS_STYLE

_SCRIPT = Path(__file__).resolve()
_REPO = _SCRIPT.parents[1]

KEY_PINS = frozenset(
    {
        "VPWR",
        "VGND",
        "clk",
        "rst_n",
        "pcpi_valid",
        "pcpi_ready",
        "pcpi_wait",
        "pcpi_wr",
    }
)

MINIMAL_PINS = frozenset({"VPWR", "VGND", "clk", "rst_n"})


def parse_def_dbu(def_text: str) -> float:
    m = re.search(r"UNITS\s+DISTANCE\s+MICRONS\s+(\d+)\s*;", def_text)
    return float(m.group(1)) if m else 1000.0


def parse_def_pin_centers(def_path: Path) -> dict[str, tuple[float, float]]:
    text = def_path.read_text(encoding="utf-8", errors="replace")
    dbu = parse_def_dbu(text)
    i0 = text.find("\nPINS ")
    if i0 < 0:
        return {}
    i1 = text.find("\nEND PINS", i0)
    if i1 < 0:
        return {}
    sec = text[i0:i1]
    pins: dict[str, tuple[float, float]] = {}
    for m in re.finditer(r"^\s+-\s+([^\s]+)\s+\+ NET", sec, re.MULTILINE):
        name = m.group(1).strip()
        chunk = sec[m.start() : m.start() + 1600]
        pm = re.search(r"(?:PLACED|FIXED)\s+\(\s*(\d+)\s+(\d+)\s*\)", chunk)
        if not pm:
            continue
        x = float(pm.group(1)) / dbu
        y = float(pm.group(2)) / dbu
        if name not in pins:
            pins[name] = (x, y)
    return pins


def filter_pins(
    pins: dict[str, tuple[float, float]],
    mode: str,
    pins_regex: str | None,
) -> list[tuple[str, float, float]]:
    """Build pin list from mode, then optionally keep only names matching pins_regex."""
    rx = re.compile(pins_regex) if pins_regex else None

    if mode == "none":
        candidates: list[tuple[str, tuple[float, float]]] = []
        if rx:
            candidates = list(pins.items())
    elif mode == "all":
        candidates = list(pins.items())
    elif mode == "minimal":
        candidates = [(n, pins[n]) for n in sorted(MINIMAL_PINS) if n in pins]
    elif mode == "key":
        candidates = [(n, pins[n]) for n in sorted(KEY_PINS) if n in pins]
    else:
        print(f"Unknown --pins mode: {mode}", file=sys.stderr)
        sys.exit(1)

    out: list[tuple[str, float, float]] = []
    for n, xy in candidates:
        if rx and not rx.search(n):
            continue
        out.append((n, xy[0], xy[1]))
    return sorted(out, key=lambda t: t[0])


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
True native KLayout export (exact stipples + same UI as reviewers expect):
  1) Install KLayout + SKY130 tech (e.g. efabless/sky130_klayout_pdk or mabrains/sky130_klayout_pdk).
  2) Open this GDS; load technology so sky130.lyp applies.
  3) File > Save as image (choose high resolution), or use a saved screenshot.

This script reproduces the .lyp *fill colors* in matplotlib; hatch/stipple
patterns are not duplicated.
""",
    )
    ap.add_argument("--gds", type=Path, default=_REPO / "ol2/runs/DENSITY_AGGRESSIVE/final/gds/xsc_top.gds")
    ap.add_argument("--def", dest="def_path", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=_REPO / "paper/figures/xsc_layout_sky130_pdk.png")
    ap.add_argument("--dpi", type=int, default=600)
    ap.add_argument("--width-in", type=float, default=5.0)
    ap.add_argument(
        "--bg",
        choices=("black", "white"),
        default="black",
        help="Canvas color (paper figures often use black like layout viewers).",
    )
    ap.add_argument(
        "--pins",
        choices=("none", "minimal", "key", "all"),
        default="key",
        help="Which DEF pins to consider before --pins-regex filter.",
    )
    ap.add_argument(
        "--pins-regex",
        type=str,
        default=None,
        help="Optional Python regex (re.search): only label pins whose names match. "
        "Example: '^pcpi_(valid|ready|wait|wr)$' or 'insn\\[0\\]'. With --pins none, "
        "labels every pin that matches the regex.",
    )
    ap.add_argument(
        "--pin-fontsize",
        type=float,
        default=5.5,
        help="Label size (pt). Lower if using --pins all.",
    )
    args = ap.parse_args()

    if not args.gds.is_file():
        print(f"Missing GDS: {args.gds}", file=sys.stderr)
        sys.exit(1)

    pin_entries: list[tuple[str, float, float]] = []
    if args.pins != "none" or args.pins_regex:
        if not args.def_path or not args.def_path.is_file():
            print("WARN: labels need --def; skipping labels", file=sys.stderr)
        else:
            pin_entries = filter_pins(
                parse_def_pin_centers(args.def_path),
                args.pins,
                args.pins_regex,
            )

    bg = "#000000" if args.bg == "black" else "#ffffff"
    if args.bg == "black":
        fg = "#eeeeee"
        pin_outline = [
            patheffects.Stroke(linewidth=2.5, foreground="black"),
            patheffects.Normal(),
        ]
    else:
        fg = "#111111"
        pin_outline = [
            patheffects.Stroke(linewidth=2.0, foreground="white"),
            patheffects.Normal(),
        ]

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
        if spec not in SKY130_GDS_STYLE:
            continue
        if len(p.points) < 3:
            continue
        by_layer[spec].append(p.points)

    bbox = cell.bounding_box()
    if bbox is None:
        print("Empty GDS bbox.", file=sys.stderr)
        sys.exit(1)
    (x0, y0), (x1, y1) = bbox
    pad = max(x1 - x0, y1 - y0) * 0.012
    w_in = args.width_in
    h_in = w_in * (y1 - y0) / max(x1 - x0, 1e-9)

    fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=120)
    ax.set_facecolor(bg)
    fig.patch.set_facecolor(bg)
    ax.set_aspect("equal")
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
    ax.axis("off")

    for spec in sorted(by_layer.keys(), key=lambda s: len(by_layer[s])):
        c, a = SKY130_GDS_STYLE[spec]
        pc = PolyCollection(
            by_layer[spec],
            facecolors=c,
            edgecolors="none",
            linewidths=0,
            alpha=a,
            rasterized=True,
        )
        ax.add_collection(pc)

    fs = args.pin_fontsize
    for name, px, py in pin_entries:
        short = name if len(name) < 22 else name[:19] + "…"
        ax.annotate(
            short,
            (px, py),
            fontsize=fs,
            color=fg,
            ha="center",
            va="bottom",
            path_effects=pin_outline,
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        args.out,
        format="png",
        dpi=args.dpi,
        facecolor=bg,
        edgecolor="none",
        bbox_inches="tight",
        pad_inches=0.02,
    )
    fig.savefig(
        args.out.with_suffix(".pdf"),
        format="pdf",
        facecolor=bg,
        edgecolor="none",
        bbox_inches="tight",
        pad_inches=0.02,
    )
    plt.close(fig)
    print(f"Wrote {args.out}", flush=True)


if __name__ == "__main__":
    main()
