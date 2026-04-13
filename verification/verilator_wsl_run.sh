#!/bin/bash
if ! grep -q '#include <cmath>' /tmp/xsc_ver/tb_sng.cpp 2>/dev/null; then
  sed -i '/#include "verilated.h"/a #include <cmath>' /tmp/xsc_ver/tb_sng.cpp
fi

cd /tmp/xsc_ver

RTLDIR="/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl"
PKG="$RTLDIR/include/xsc_pkg.sv"
# Note: --no-check-module-name is not supported on Verilator 5.020; -Wno-DECLFILENAME covers the isqrt/filename case.
VFLAGS="--sv -Wno-TIMESCALEMOD -Wno-UNUSEDPARAM -Wno-VARHIDDEN -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-DECLFILENAME --error-limit 20"

echo "=== LINT CHECK ==="
verilator --lint-only $VFLAGS $PKG $RTLDIR/sng_unit.sv    --top-module sng_unit    2>&1 && echo "sng_unit: OK"
verilator --lint-only $VFLAGS $PKG $RTLDIR/scc_monitor.sv --top-module scc_monitor 2>&1 && echo "scc_monitor: OK"
verilator --lint-only $VFLAGS $PKG $RTLDIR/scdot_unit.sv  --top-module scdot_unit  2>&1 && echo "scdot_unit: OK"
verilator --lint-only $VFLAGS $PKG $RTLDIR/scwt_reg.sv    --top-module scwt_reg    2>&1 && echo "scwt_reg: OK"
verilator --lint-only $VFLAGS $PKG $RTLDIR/sng_unit.sv $RTLDIR/scc_monitor.sv $RTLDIR/scdot_unit.sv $RTLDIR/scwt_reg.sv $RTLDIR/xsc_top.sv --top-module xsc_top 2>&1 && echo "xsc_top: OK"

echo ""
echo "=== BUILD SNG ==="
verilator --cc --exe --build $VFLAGS $PKG $RTLDIR/sng_unit.sv tb_sng.cpp --top-module sng_unit -o sim_sng 2>&1
[ -f obj_dir/sim_sng ] && ./obj_dir/sim_sng || echo "BUILD FAILED: sim_sng not produced"

echo ""
echo "=== BUILD SCC ==="
verilator --cc --exe --build $VFLAGS $PKG $RTLDIR/scc_monitor.sv tb_scc.cpp --top-module scc_monitor -o sim_scc 2>&1
[ -f obj_dir/sim_scc ] && ./obj_dir/sim_scc || echo "BUILD FAILED: sim_scc not produced"

echo ""
echo "=== BUILD SCDOT ==="
verilator --cc --exe --build $VFLAGS $PKG $RTLDIR/scc_monitor.sv $RTLDIR/scdot_unit.sv tb_scdot.cpp --top-module scdot_unit -o sim_scdot 2>&1
[ -f obj_dir/sim_scdot ] && ./obj_dir/sim_scdot || echo "BUILD FAILED: sim_scdot not produced"

echo ""
echo "=== BUILD XSC TOP ==="
verilator --cc --exe --build $VFLAGS $PKG $RTLDIR/sng_unit.sv $RTLDIR/scc_monitor.sv $RTLDIR/scdot_unit.sv $RTLDIR/scwt_reg.sv $RTLDIR/xsc_top.sv tb_xsc_top.cpp --top-module xsc_top -o sim_xsc_top 2>&1
[ -f obj_dir/sim_xsc_top ] && ./obj_dir/sim_xsc_top || echo "BUILD FAILED: sim_xsc_top not produced"
