#!/bin/bash
set -e
cd "$(dirname "$0")"

rm -f xsc_stats.rpt xsc_timing.rpt xsc_netlist.v yosys.log

echo "[1/3] Running Yosys Synthesis to SKY130 HD..."
yosys -c synth_xsc.tcl > yosys.log 2>&1

echo "[2/3] Skipping OpenSTA (STA tool unavailable in PATH)..."

echo "[3/3] Extracting Table II Metrics..."
AREA=$(grep "Chip area" xsc_stats.rpt | awk '{print $NF}')
if [ -z "$AREA" ]; then
    echo "Synthesis failed or stat missing. Check yosys.log."
    exit 1
fi
GE=$(echo "$AREA / 4.14" | bc -l)

GE_INT=${GE%.*}
OVERHEAD=$(echo "scale=2; ($GE_INT / 3500) * 100" | bc -l)

echo "================================================="
echo "               FINAL XSC METRICS                 "
echo "================================================="
echo " Total Area:             $AREA um^2"
echo " Gate Equivalents:       $GE_INT GE"
echo " PCPI Overhead (%):      $OVERHEAD %"
echo "================================================="
