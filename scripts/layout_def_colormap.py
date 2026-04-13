#!/usr/bin/env python3
"""
Publication-quality layout plots from OpenLane DEF (+ optional GDS underlay).

Maps standard-cells to logical blocks using hierarchical net-name prefixes preserved
in the DEF NETS section (e.g. u_sng.*, u_scdot.*). Flat instance names in COMPONENTS
are attributed by connectivity.

This flow works with the post-route DEF written by OpenROAD; hierarchy is flattened
in COMPONENTS but net names still carry submodule prefixes.

Usage (from repo root, after a successful run):
  python scripts/layout_def_colormap.py \\
    --def ol2/runs/RUN_.../final/def/xsc_top.def \\
    --gds ol2/runs/RUN_.../final/gds/xsc_top.gds \\
    --out-prefix paper/figures/xsc_dense_RUN

Outputs: *_full_title.png/pdf/svg, *_full_notitle.* , *_zoom_title.* , *_zoom_notitle.*
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.collections import PolyCollection

# Optional GDS underlay
try:
    import gdstk
except ImportError:
    gdstk = None  # type: ignore

# Muted palette for print
BLOCK_COLORS: dict[str, tuple[str, str]] = {
    "SCGEN": ("#5B7A8C", "SCGEN (SNG)"),
    "SCDOT": ("#C4A35A", "SCDOT + accum."),
    "SCC": ("#8E6B9E", "SCC monitor"),
    "SCRD_SCWT": ("#6E9B6E", "Thresh. reg / SCWT"),
    "control": ("#B07A6A", "Control FSM / glue"),
    "io": ("#9AA0A8", "IO / pads"),
    "fill": ("#E8E8E8", "Fill / tap / antenna"),
    "unassigned": ("#D8D8D8", "Unassigned"),
}

GDS_LAYER_STYLE: dict[tuple[int, int], tuple[str, float]] = {
    (67, 20): ("#1d3557", 0.45),
    (68, 20): ("#457b9d", 0.4),
    (69, 20): ("#a8dadc", 0.35),
    (70, 20): ("#e63946", 0.3),
    (66, 20): ("#6c757d", 0.22),
    (65, 20): ("#adb5bd", 0.18),
    (64, 20): ("#dee2e6", 0.15),
    (67, 44): ("#264653", 0.28),
    (66, 44): ("#2a9d8f", 0.25),
}

NET_BLOCK_PREFIXES: tuple[tuple[str, str], ...] = (
    ("u_sng.", "SCGEN"),
    ("u_scdot.", "SCDOT"),
    ("u_scc.", "SCC"),
    ("u_threshold.", "SCRD_SCWT"),
)

re_net_header = re.compile(r"^\s+-\s+(\S+)\s+(.*)$")
re_connection = re.compile(r"\(\s*([^\s()]+)\s+([^\s()]+)\s*\)")
re_placed = re.compile(r"PLACED\s+\(\s*(\d+)\s+(\d+)\s*\)")
re_fixed = re.compile(r"FIXED\s+\(\s*(\d+)\s+(\d+)\s*\)")
re_component_start = re.compile(r"^\s+-\s+(\S+)\s+(\S+)")


def def_unescape(name: str) -> str:
    return name.replace("\\[", "[").replace("\\]", "]")


def net_block(net: str) -> str | None:
    n = def_unescape(net)
    for pref, lab in NET_BLOCK_PREFIXES:
        if n.startswith(pref) or n.startswith(def_unescape(pref)):
            return lab
    return None


def is_fill_instance(name: str) -> bool:
    u = name.upper()
    return (
        u.startswith("FILLER_")
        or u.startswith("FILL_")
        or u.startswith("TAP_")
        or u.startswith("ANTENNA_")
        or u.startswith("OBS_")
    )


def is_io_instance(name: str) -> bool:
    u = name.lower()
    return u.startswith("input") or u.startswith("output") or u.startswith("in_") or u.startswith("out_")


def parse_def(path: Path) -> tuple[dict[str, tuple[float, float]], dict[str, Counter[str]], tuple[float, float, float, float], float]:
    text = path.read_text(encoding="utf-8", errors="replace")
    dbu = 1000.0
    for line in text.splitlines():
        if "UNITS DISTANCE MICRONS" in line:
            parts = line.split()
            if len(parts) >= 5:
                try:
                    dbu = float(parts[4])
                except ValueError:
                    pass
            break

    m_die = re.search(r"DIEAREA\s+\(\s*(\d+)\s+(\d+)\s*\)\s+\(\s*(\d+)\s+(\d+)\s*\)\s*;", text, re.MULTILINE)
    if not m_die:
        raise ValueError("DIEAREA not found in DEF")
    dx0, dy0, dx1, dy1 = map(float, m_die.groups())
    die_um = (dx0 / dbu, dy0 / dbu, dx1 / dbu, dy1 / dbu)

    try:
        comp_start = text.index("\nCOMPONENTS ")
        pins_start = text.index("\nPINS ", comp_start)
        nets_start = text.index("\nNETS ", pins_start)
        end_nets = text.index("\nEND NETS", nets_start)
    except ValueError as e:
        raise ValueError("DEF missing COMPONENTS/PINS/NETS/END NETS") from e

    comp_section = text[comp_start:nets_start]
    placements: dict[str, tuple[float, float]] = {}
    for line in comp_section.splitlines():
        mcs = re_component_start.match(line)
        if not mcs:
            continue
        inst, cell = mcs.group(1), mcs.group(2)
        mp = re_placed.search(line) or re_fixed.search(line)
        if not mp:
            continue
        x, y = float(mp.group(1)), float(mp.group(2))
        placements[inst] = (x / dbu, y / dbu)

    net_section = text[nets_start:end_nets]
    inst_blocks: dict[str, Counter[str]] = defaultdict(Counter)
    current_first_line: str | None = None
    for line in net_section.splitlines():
        if line.strip().startswith("- "):
            current_first_line = line
            m = re_net_header.match(line)
            if not m:
                continue
            net_name = m.group(1)
            rest = m.group(2)
            blk = net_block(net_name)
            if not blk:
                continue
            for inst, _pin in re_connection.findall(rest):
                if inst in ("PIN",):
                    continue
                inst_blocks[inst][blk] += 1
        # continuation lines only contain geometry, not new connections
        elif current_first_line is None:
            continue

    return placements, inst_blocks, die_um, dbu


def classify_instance(name: str, inst_blocks: dict[str, Counter[str]]) -> str:
    if is_fill_instance(name):
        return "fill"
    if is_io_instance(name):
        return "io"
    if name not in inst_blocks or sum(inst_blocks[name].values()) == 0:
        return "control"
    return inst_blocks[name].most_common(1)[0][0]


def collect_gds_polys(gds_path: Path) -> dict[tuple[int, int], list]:
    if gdstk is None or not gds_path.is_file():
        return {}
    lib = gdstk.read_gds(str(gds_path))
    tops = lib.top_level()
    if not tops:
        return {}
    flat = tops[0].flatten()
    by_layer: dict[tuple[int, int], list] = defaultdict(list)
    for p in flat.polygons:
        spec = (p.layer, p.datatype)
        if spec not in GDS_LAYER_STYLE:
            continue
        pts = p.points
        if len(pts) < 3:
            continue
        by_layer[spec].append(pts)
    return by_layer


def draw_figure(
    *,
    placements: dict[str, tuple[float, float]],
    inst_blocks: dict[str, Counter[str]],
    die_um: tuple[float, float, float, float],
    by_layer: dict[tuple[int, int], list],
    title: str | None,
    zoom_bbox_um: tuple[float, float, float, float] | None,
    width_in: float,
    dpi: int,
    metal_alpha_scale: float,
) -> plt.Figure:
    x0d, y0d, x1d, y1d = die_um
    if zoom_bbox_um:
        x0, y0, x1, y1 = zoom_bbox_um
    else:
        x0, y0, x1, y1 = x0d, y0d, x1d, y1d

    pad = max(x1 - x0, y1 - y0) * 0.03
    fig_h = width_in * (y1 - y0) / max(x1 - x0, 1e-6)
    fig, ax = plt.subplots(figsize=(width_in, fig_h), dpi=dpi)

    ax.set_aspect("equal")
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
    ax.set_xlabel(r"$\mu$m", fontsize=11)
    ax.set_ylabel(r"$\mu$m", fontsize=11)
    if title:
        ax.set_title(title, fontsize=13, fontweight="600", pad=8)

    # GDS underlay (draw smaller layers first)
    for spec in sorted(by_layer.keys(), key=lambda s: len(by_layer[s])):
        color, a = GDS_LAYER_STYLE[spec]
        a = min(1.0, a * metal_alpha_scale)
        pc = PolyCollection(
            by_layer[spec],
            facecolors=color,
            edgecolors="none",
            linewidths=0,
            alpha=a,
            rasterized=True,
        )
        ax.add_collection(pc)

    groups: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for inst, xy in placements.items():
        cat = classify_instance(inst, inst_blocks)
        if zoom_bbox_um:
            ix, iy = xy
            if not (x0 <= ix <= x1 and y0 <= iy <= y1):
                if cat == "fill":
                    continue
        groups[cat].append(xy)

    for cat in ("fill", "unassigned", "io", "control", "SCRD_SCWT", "SCC", "SCGEN", "SCDOT"):
        pts = groups.get(cat, [])
        if not pts:
            continue
        if cat == "fill":
            c, _ = BLOCK_COLORS["fill"]
            ax.scatter(
                [p[0] for p in pts],
                [p[1] for p in pts],
                s=2,
                c=c,
                alpha=0.35,
                linewidths=0,
                zorder=4,
            )
        else:
            c, _ = BLOCK_COLORS.get(cat, BLOCK_COLORS["unassigned"])
            ax.scatter(
                [p[0] for p in pts],
                [p[1] for p in pts],
                s=5,
                c=c,
                alpha=0.85,
                linewidths=0,
                zorder=5,
                edgecolors="none",
            )

    # Module bounding boxes from group scatter extent
    for cat in ("SCGEN", "SCDOT", "SCC", "SCRD_SCWT", "control"):
        pts = groups.get(cat, [])
        if len(pts) < 3:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        margin = 2.0
        bx0, bx1 = min(xs) - margin, max(xs) + margin
        by0, by1 = min(ys) - margin, max(ys) + margin
        c, lbl = BLOCK_COLORS[cat]
        rect = mpatches.Rectangle(
            (bx0, by0),
            bx1 - bx0,
            by1 - by0,
            linewidth=1.1,
            edgecolor=c,
            facecolor="none",
            linestyle="--",
            zorder=6,
        )
        ax.add_patch(rect)
        ax.text(
            bx0 + 0.5,
            by1 + 1.5,
            lbl.split("(")[0].strip(),
            fontsize=8,
            color=c,
            va="bottom",
            ha="left",
            zorder=7,
        )

    ax.set_facecolor("#fafafa")
    for spine in ax.spines.values():
        spine.set_linewidth(0.8)
    return fig


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--def", dest="def_path", type=Path, required=True)
    ap.add_argument("--gds", dest="gds_path", type=Path, default=None)
    ap.add_argument("--out-prefix", type=Path, required=True)
    ap.add_argument("--dpi", type=int, default=450)
    ap.add_argument("--width-in", type=float, default=4.2)
    ap.add_argument("--metal-alpha", type=float, default=1.0, help="Scale GDS metal layer alpha.")
    ap.add_argument("--zoom-margin-um", type=float, default=5.0, help="Margin around non-fill cells for zoom.")
    ap.add_argument("--skip-gds", action="store_true", help="Cell colors only (no GDS flatten / faster).")
    args = ap.parse_args()

    placements, inst_blocks, die_um, _dbu = parse_def(args.def_path)
    by_layer: dict[tuple[int, int], list] = {}
    if args.gds_path and not args.skip_gds:
        by_layer = collect_gds_polys(args.gds_path)

    # Zoom bbox: tight around non-fill standard cells
    xs: list[float] = []
    ys: list[float] = []
    for inst, xy in placements.items():
        if is_fill_instance(inst):
            continue
        xs.append(xy[0])
        ys.append(xy[1])
    if xs:
        m = args.zoom_margin_um
        zoom = (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)
    else:
        zoom = None

    args.out_prefix.parent.mkdir(parents=True, exist_ok=True)
    base = args.def_path.stem

    variants = [
        ("full_title", None, f"XSC macro ({base}) — block coloring + routing"),
        ("full_notitle", None, None),
        ("zoom_title", zoom, f"XSC macro — zoomed ({base})"),
        ("zoom_notitle", zoom, None),
    ]

    legend_patches = [
        mpatches.Patch(color=BLOCK_COLORS[k][0], label=BLOCK_COLORS[k][1])
        for k in ("SCGEN", "SCDOT", "SCC", "SCRD_SCWT", "control", "io", "fill", "unassigned")
    ]

    for suffix, zb, ttl in variants:
        fig = draw_figure(
            placements=placements,
            inst_blocks=inst_blocks,
            die_um=die_um,
            by_layer=by_layer,
            title=ttl,
            zoom_bbox_um=zb,
            width_in=args.width_in,
            dpi=args.dpi,
            metal_alpha_scale=args.metal_alpha,
        )
        fig.legend(handles=legend_patches, loc="lower left", bbox_to_anchor=(0.02, 0.02), fontsize=7, framealpha=0.92)
        for ext in ("png", "pdf", "svg"):
            outp = args.out_prefix.with_name(f"{args.out_prefix.name}_{suffix}.{ext}")
            fig.savefig(outp, format=ext, bbox_inches="tight", pad_inches=0.03)
            print("Wrote", outp, flush=True)
        plt.close(fig)

    print(
        "\nNote: OpenLane target `xsc_top` is the PCPI coprocessor block only (no PicoRV32 inside this GDS).\n"
        "For PicoRV32 vs XSC colors, point this script at the full-chip DEF (e.g. picorv32_xsc_top) and extend NET_BLOCK_PREFIXES.",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
