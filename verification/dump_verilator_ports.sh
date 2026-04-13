#!/bin/bash
set -u
RTLDIR="/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl"
PKG="$RTLDIR/include/xsc_pkg.sv"
VFLAGS="--sv -Wno-TIMESCALEMOD -Wno-UNUSEDPARAM -Wno-VARHIDDEN -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-DECLFILENAME --error-limit 20"
OUT="/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification/verilator_port_dump.txt"
: > "$OUT"

run_one() {
  local top="$1"
  local srcfiles="$2"
  local mdir="$3"
  rm -rf "$mdir"
  mkdir -p "$mdir"
  echo "" >> "$OUT"
  echo "### verilator --cc $top --Mdir $mdir" >> "$OUT"
  verilator --cc $VFLAGS $PKG $srcfiles --top-module "$top" --Mdir "$mdir" >> "$OUT" 2>&1
  echo "exit:$?" >> "$OUT"
  local hdr="$mdir/V${top}.h"
  if [[ -f "$hdr" ]]; then
    echo "--- grep VL_ $hdr ---" >> "$OUT"
    grep -E "VL_IN|VL_OUT|VL_INOUT" "$hdr" >> "$OUT" || echo "(no VL_IN lines; showing signal section)" >> "$OUT"
    grep -E "^\s*(void|uint32_t|CData|IData|SData|QData)" "$hdr" | head -40 >> "$OUT" || true
  else
    echo "MISSING $hdr" >> "$OUT"
    ls -la "$mdir" >> "$OUT" 2>&1 || true
  fi
}

run_one sng_unit "$RTLDIR/sng_unit.sv" "/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification/hdr_sng"
run_one scc_monitor "$RTLDIR/scc_monitor.sv" "/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification/hdr_scc"
run_one scdot_unit "$RTLDIR/scc_monitor.sv $RTLDIR/scdot_unit.sv" "/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification/hdr_scdot"

cat "$OUT"
