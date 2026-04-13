#!/usr/bin/env bash
set -euo pipefail
WORK=/work
LIB=${WORK}/openlane/runs/xsc_run/tmp/synthesis/1-sky130_fd_sc_hd__tt_025C_1v80.no_pg.lib
RTL=${WORK}/rtl
OUT=${WORK}/synth_artifacts
mkdir -p "$OUT"

cat > /tmp/xsc_synth.tcl << EOF
yosys -import
read_verilog -sv ${RTL}/include/xsc_pkg.sv
read_verilog -sv ${RTL}/sng_unit.sv
read_verilog -sv ${RTL}/scdot_unit.sv
read_verilog -sv ${RTL}/scwt_reg.sv
read_verilog -sv ${RTL}/scc_monitor.sv
read_verilog -sv ${RTL}/xsc_top.sv
hierarchy -top xsc_top -check
synth -top xsc_top -flatten
dfflibmap -liberty ${LIB}
# Default ABC script stalls on this FSM; -fast completes (delay target from -D not applied per yosys -fast semantics).
abc -liberty ${LIB} -fast
stat -liberty ${LIB}
write_verilog -noattr ${OUT}/xsc_mapped.v
EOF

yosys /tmp/xsc_synth.tcl 2>&1 | tee "${OUT}/xsc_yosys.log"
