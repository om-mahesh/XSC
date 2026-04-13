"""
SKY130 GDS (layer, datatype) → display colors matching mabrains/sky130_klayout_pdk
sky130.lyp *.drawing entries (fill color = line 17 steps before name line in .lyp).

Source: https://github.com/mabrains/sky130_klayout_pdk (Feb 2025 snapshot).
Use for matplotlib renders that should resemble KLayout’s default SKY130 palette.
"""
from __future__ import annotations

# (layer, datatype): (fill_hex, alpha) — alpha <1 softens dense well/substrate clutter.
SKY130_GDS_STYLE: dict[tuple[int, int], tuple[str, float]] = {
    (64, 20): ("#ff00ff", 0.28),  # nwell.drawing
    (65, 20): ("#00ff00", 0.35),  # diff.drawing
    (66, 20): ("#ff8000", 0.85),  # poly.drawing
    (66, 44): ("#ffffcc", 0.9),  # licon1.drawing
    (67, 20): ("#ffe6bf", 0.95),  # li1.drawing
    (67, 44): ("#ccccd9", 0.95),  # mcon.drawing
    (68, 20): ("#0000ff", 0.92),  # met1.drawing
    (68, 44): ("#5e00e6", 0.92),  # via.drawing
    (69, 20): ("#ff00ff", 0.92),  # met2.drawing
    (69, 44): ("#ff8000", 0.9),  # via2.drawing
    (70, 20): ("#00ffff", 0.92),  # met3.drawing
    (70, 44): ("#268c6b", 0.9),  # via3.drawing
    (71, 20): ("#5e00e6", 0.92),  # met4.drawing
    (71, 44): ("#ffff00", 0.9),  # via4.drawing
    (72, 20): ("#d9cc00", 0.92),  # met5.drawing
}
