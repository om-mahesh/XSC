#!/usr/bin/env bash
set -euo pipefail
WORK=/work
LIB=${WORK}/openlane/runs/xsc_run/tmp/synthesis/1-sky130_fd_sc_hd__tt_025C_1v80.no_pg.lib
OUT=${WORK}/synth_artifacts
mkdir -p "$OUT"

wget -q https://raw.githubusercontent.com/YosysHQ/picorv32/master/picorv32.v -O /tmp/picorv32.v

cat > /tmp/pico_synth.tcl << EOF
yosys -import
read_verilog /tmp/picorv32.v
hierarchy -top picorv32 -check
synth -top picorv32 -flatten
dfflibmap -liberty ${LIB}
abc -liberty ${LIB} -fast
stat -liberty ${LIB}
write_verilog -noattr ${OUT}/pico_mapped.v
EOF

yosys /tmp/pico_synth.tcl 2>&1 | tee "${OUT}/pico_yosys.log"
