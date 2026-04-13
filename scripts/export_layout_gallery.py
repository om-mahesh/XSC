#!/usr/bin/env python3
"""
Populate paper/figures/xsc_layout_gallery/ with every layout raster style in this repo.

Uses the DENSITY_AGGRESSIVE sign-off GDS (override with --gds). Copies GDS (+ DEF)
into the gallery folder for one-stop browsing.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
_REPO = _SCRIPT.parents[1]
_DEFAULT_GDS = _REPO / "ol2/runs/DENSITY_AGGRESSIVE/final/gds/xsc_top.gds"
_DEFAULT_DEF = _REPO / "ol2/runs/DENSITY_AGGRESSIVE/final/def/xsc_top.def"
_GALLERY = _REPO / "paper/figures/xsc_layout_gallery"


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=_REPO)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gds", type=Path, default=_DEFAULT_GDS)
    ap.add_argument("--def", dest="def_path", type=Path, default=_DEFAULT_DEF)
    ap.add_argument("--gallery", type=Path, default=_GALLERY)
    ap.add_argument("--dpi", type=int, default=500)
    ap.add_argument(
        "--skip-colormap",
        action="store_true",
        help="Skip DEF/hierarchy overlay (faster).",
    )
    args = ap.parse_args()

    py = sys.executable

    if not args.gds.is_file():
        print(f"Missing GDS: {args.gds}", file=sys.stderr)
        sys.exit(1)

    gdir = args.gallery
    gdir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(args.gds, gdir / "xsc_top.gds")
    print(f"Copied GDS -> {gdir / 'xsc_top.gds'}", flush=True)
    if args.def_path.is_file():
        shutil.copy2(args.def_path, gdir / "xsc_top.def")
        print(f"Copied DEF -> {gdir / 'xsc_top.def'}", flush=True)

    dpi = str(args.dpi)

    run(
        [
            py,
            str(_REPO / "scripts/render_openlane_gds.py"),
            "--gds",
            str(args.gds),
            "--out",
            str(gdir / "01_openlane_metal_palette.png"),
            "--dpi",
            dpi,
            "--width-in",
            "3.5",
        ]
    )

    run(
        [
            py,
            str(_REPO / "scripts/render_layout_paper.py"),
            "--gds",
            str(args.gds),
            "--out",
            str(gdir / "02_paper_ieee_muted_with_title.png"),
            "--dpi",
            dpi,
            "--width-in",
            "3.45",
        ]
    )
    run(
        [
            py,
            str(_REPO / "scripts/render_layout_paper.py"),
            "--gds",
            str(args.gds),
            "--out",
            str(gdir / "03_paper_ieee_muted_no_title.png"),
            "--dpi",
            dpi,
            "--width-in",
            "3.45",
            "--no-title",
        ]
    )

    run(
        [
            py,
            str(_REPO / "scripts/render_layout_eda_style.py"),
            "--gds",
            str(args.gds),
            "--out",
            str(gdir / "04_eda_viewer_black_fullbleed.png"),
            "--dpi",
            dpi,
            "--width-in",
            "5.0",
        ]
    )
    run(
        [
            py,
            str(_REPO / "scripts/render_layout_eda_style.py"),
            "--gds",
            str(args.gds),
            "--out",
            str(gdir / "05_eda_viewer_black_with_um_axes.png"),
            "--dpi",
            dpi,
            "--width-in",
            "5.0",
            "--axes",
        ]
    )

    run(
        [
            py,
            str(_REPO / "scripts/render_openlane_gds.py"),
            "--gds",
            str(args.gds),
            "--out",
            str(gdir / "06_dense_metal_palette_wide.png"),
            "--dpi",
            dpi,
            "--width-in",
            "5.0",
        ]
    )

    if not args.skip_colormap:
        if not args.def_path.is_file():
            print("WARN: missing DEF, skipping hierarchy colormap", file=sys.stderr)
        else:
            prefix = gdir / "07_hier_blocks_by_net"
            run(
                [
                    py,
                    str(_REPO / "scripts/layout_def_colormap.py"),
                    "--def",
                    str(args.def_path),
                    "--gds",
                    str(args.gds),
                    "--out-prefix",
                    str(prefix),
                    "--dpi",
                    dpi,
                    "--width-in",
                    "4.2",
                ]
            )

    # 8) Cell-only block map (no GDS flatten — fast diagnostic)
    if not args.skip_colormap and args.def_path.is_file():
        prefix8 = gdir / "08_hier_blocks_cells_only"
        run(
            [
                py,
                str(_REPO / "scripts/layout_def_colormap.py"),
                "--def",
                str(args.def_path),
                "--out-prefix",
                str(prefix8),
                "--dpi",
                dpi,
                "--width-in",
                "4.2",
                "--skip-gds",
            ]
        )

    # 9–10) SKY130 .lyp-matched colors + DEF pin labels (matplotlib)
    if args.def_path.is_file():
        run(
            [
                py,
                str(_REPO / "scripts/render_layout_sky130_pdk.py"),
                "--gds",
                str(args.gds),
                "--def",
                str(args.def_path),
                "--out",
                str(gdir / "09_sky130_pdk_colors_pins_key_black.png"),
                "--pins",
                "key",
                "--dpi",
                dpi,
                "--width-in",
                "5.0",
            ]
        )
        run(
            [
                py,
                str(_REPO / "scripts/render_layout_sky130_pdk.py"),
                "--gds",
                str(args.gds),
                "--def",
                str(args.def_path),
                "--out",
                str(gdir / "10_sky130_pdk_colors_pins_key_white.png"),
                "--pins",
                "key",
                "--dpi",
                dpi,
                "--width-in",
                "5.0",
                "--bg",
                "white",
            ]
        )
        run(
            [
                py,
                str(_REPO / "scripts/render_layout_sky130_pdk.py"),
                "--gds",
                str(args.gds),
                "--def",
                str(args.def_path),
                "--out",
                str(gdir / "11_sky130_pdk_pins_regex_handshake_black.png"),
                "--pins",
                "all",
                "--pins-regex",
                r"^pcpi_(valid|ready|wait|wr)$",
                "--dpi",
                dpi,
                "--width-in",
                "5.0",
                "--pin-fontsize",
                "7",
            ]
        )
        run(
            [
                py,
                str(_REPO / "scripts/render_layout_sky130_pdk.py"),
                "--gds",
                str(args.gds),
                "--def",
                str(args.def_path),
                "--out",
                str(gdir / "12_sky130_pdk_pins_regex_power_clock_black.png"),
                "--pins",
                "none",
                "--pins-regex",
                r"^(VPWR|VGND|clk|rst_n)$",
                "--dpi",
                dpi,
                "--width-in",
                "5.0",
                "--pin-fontsize",
                "7",
            ]
        )
    else:
        print("WARN: no DEF; skip 09–12 SKY130+pin renders", file=sys.stderr)

    index = gdir / "INDEX.txt"
    lines = [
        "xsc_top layout gallery (SKY130, OpenLane sign-off copy: xsc_top.gds, xsc_top.def)\n",
        "Pick one style; PDF/SVG sit next to PNGs where generated.\n",
        "\n",
        "01_openlane_metal_palette.png/pdf - original bright metal stack (narrow)\n",
        "02_paper_ieee_muted_with_title.png/pdf - muted print style + title\n",
        "03_paper_ieee_muted_no_title.png/pdf   - muted, caption-ready\n",
        "04_eda_viewer_black_fullbleed.png/pdf  - black canvas, saturated layers\n",
        "05_eda_viewer_black_with_um_axes.png/pdf - black + white um axes\n",
        "06_dense_metal_palette_wide.png/pdf    - bright metals, wide figure\n",
        "07_hier_blocks_by_net_{full,zoom}_{title,notitle}.png/pdf/svg - blocks + GDS metal\n",
        "08_hier_blocks_cells_only_{full,zoom}_{title,notitle}.png/pdf/svg - blocks only\n",
        "09_sky130_pdk_colors_pins_key_black.png/pdf - sky130.lyp colors + DEF pins (black bg)\n",
        "10_sky130_pdk_colors_pins_key_white.png/pdf - same on white bg\n",
        "11_sky130_pdk_pins_regex_handshake_black.png/pdf - only pcpi_valid/ready/wait/wr labels\n",
        "12_sky130_pdk_pins_regex_power_clock_black.png/pdf - only VPWR/VGND/clk/rst_n (--pins-regex)\n",
        "\n",
        "Custom labels: python scripts/render_layout_sky130_pdk.py --pins all --pins-regex 'your_regex'\n",
        "KLayout pixel-perfect: scripts/klayout/README.txt\n",
        "Regenerate: python scripts/export_layout_gallery.py [--dpi 600] [--gds PATH]\n",
    ]
    index.write_text("".join(lines), encoding="utf-8")
    print(f"Wrote {index}", flush=True)
    print(f"Done. Open: {gdir}", flush=True)


if __name__ == "__main__":
    main()
