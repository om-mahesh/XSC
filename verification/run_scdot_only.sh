#!/bin/bash
cd /tmp/xsc_ver
RTLDIR="/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl"
PKG="$RTLDIR/include/xsc_pkg.sv"
VFLAGS="--sv -Wno-TIMESCALEMOD -Wno-UNUSEDPARAM -Wno-VARHIDDEN -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-DECLFILENAME --error-limit 20"
verilator --cc --exe --build $VFLAGS $PKG \
  $RTLDIR/scc_monitor.sv $RTLDIR/scdot_unit.sv tb_scdot.cpp \
  --top-module scdot_unit -o sim_scdot 2>&1
if [ -f obj_dir/sim_scdot ]; then
  ./obj_dir/sim_scdot
else
  echo "BUILD FAILED: sim_scdot not produced"
fi
