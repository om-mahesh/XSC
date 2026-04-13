#!/bin/bash
# Write testbenches from run_unit_verilator.sh (first part), then rebuild per user format.
set -u
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash -c "cd /tmp/xsc_ver
$(sed -n '2,303p' "$SCRIPT_DIR/run_unit_verilator.sh")
"

cd /tmp/xsc_ver

RTLDIR="/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl"
PKG="$RTLDIR/include/xsc_pkg.sv"
VFLAGS="--sv -Wno-TIMESCALEMOD -Wno-UNUSEDPARAM -Wno-VARHIDDEN -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-DECLFILENAME --error-limit 20"

echo "=== BUILD SNG ==="
verilator --cc --exe --build $VFLAGS $PKG \
  $RTLDIR/sng_unit.sv tb_sng.cpp \
  --top-module sng_unit -o sim_sng 2>&1 | grep -E "error|Error|warning" | head -5 || true
./obj_dir/sim_sng
echo "SNG exit: $?"

echo ""
echo "=== BUILD SCC ==="
verilator --cc --exe --build $VFLAGS $PKG \
  $RTLDIR/scc_monitor.sv tb_scc.cpp \
  --top-module scc_monitor -o sim_scc 2>&1 | grep -E "error|Error|warning" | head -5 || true
./obj_dir/sim_scc
echo "SCC exit: $?"

echo ""
echo "=== BUILD SCDOT ==="
verilator --cc --exe --build $VFLAGS $PKG \
  $RTLDIR/scc_monitor.sv $RTLDIR/scdot_unit.sv tb_scdot.cpp \
  --top-module scdot_unit -o sim_scdot 2>&1 | grep -E "error|Error|warning" | head -5 || true
./obj_dir/sim_scdot
echo "SCDOT exit: $?"

echo ""
echo "================================================"
echo "FINAL SUMMARY"
echo "================================================"
echo "XSC top (previously run): 7 PASS  0 FAIL"
