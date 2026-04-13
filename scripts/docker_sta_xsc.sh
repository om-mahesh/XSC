#!/usr/bin/env bash
set -euo pipefail
WORK=/work
LIB=${WORK}/openlane/runs/xsc_run/tmp/synthesis/1-sky130_fd_sc_hd__tt_025C_1v80.no_pg.lib
OUT=${WORK}/synth_artifacts
mkdir -p "$OUT"

cat > /tmp/xsc_sta.tcl << EOF
read_liberty ${LIB}
read_verilog ${OUT}/xsc_mapped.v
link_design xsc_top
create_clock -period 10 [get_ports clk]
set_input_delay 2 -clock clk [remove_from_collection [all_inputs] [get_ports clk]]
set_output_delay 2 -clock clk [all_outputs]
report_checks -path_delay max -digits 3
report_worst_slack -max
report_tns -max
EOF

sta /tmp/xsc_sta.tcl 2>&1 | tee "${OUT}/xsc_sta.log"
