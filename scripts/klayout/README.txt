Native SKY130 colors + stipples (matches KLayout UI exactly)
============================================================

1. Install KLayout: https://www.klayout.de/

2. Install SKY130 technology for KLayout (pick one):
   - https://github.com/efabless/sky130_klayout_pdk
   - https://github.com/mabrains/sky130_klayout_pdk

3. Start KLayout, set KLAYOUT_HOME / salt package per that repo's README so
   "sky130" technology loads sky130.lyp (layer colors and patterns).

4. File -> Open -> select xsc_top.gds from your OpenLane final/ directory.
   Choose technology sky130 when prompted.

5. Zoom to full chip. Optional: View -> Full hierarchy.

6. File -> Save current view as image (pick PNG, increase pixel width to
   2400--4800 for print).

Pad / pin names: in DEF-based flows, pin shapes are on the metal layers;
KLayout does not auto-label pin text from GDS. Use the annotation tool or
load DEF as companion if your setup supports it (e.g. LEF/DEF overlay).

For automated pin labels without KLayout, use:
  python scripts/render_layout_sky130_pdk.py --gds ... --def ... --pins key
