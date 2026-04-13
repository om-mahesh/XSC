#!/usr/bin/env bash
# Run inside: efabless/openlane Docker image; workspace mounted at /work
set -euo pipefail
WORK="${WORK:-/work}"
LIB="${WORK}/openlane/runs/xsc_run/tmp/synthesis/1-sky130_fd_sc_hd__tt_025C_1v80.no_pg.lib"
RTL="${WORK}/rtl"

if ! test -f "$LIB"; then
  echo "Missing liberty: $LIB" >&2
  exit 1
fi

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
abc -liberty ${LIB} -D 10000
stat -liberty ${LIB}
write_verilog -noattr /tmp/xsc_mapped.v
EOF

yosys /tmp/xsc_synth.tcl 2>&1 | tee /tmp/xsc_synth_log.txt

wget -q https://raw.githubusercontent.com/YosysHQ/picorv32/master/picorv32.v -O /tmp/picorv32.v

cat > /tmp/pico_synth.tcl << EOF
yosys -import
read_verilog /tmp/picorv32.v
hierarchy -top picorv32 -check
synth -top picorv32 -flatten
dfflibmap -liberty ${LIB}
abc -liberty ${LIB} -D 10000
stat -liberty ${LIB}
write_verilog -noattr /tmp/pico_mapped.v
EOF

yosys /tmp/pico_synth.tcl 2>&1 | tee /tmp/pico_synth_log.txt

cat > /tmp/xsc_sta.tcl << EOF
read_liberty ${LIB}
read_verilog /tmp/xsc_mapped.v
link_design xsc_top
create_clock -period 10 [get_ports clk]
set_input_delay 2 -clock clk [all_inputs]
set_output_delay 2 -clock clk [all_outputs]
report_checks -path_delay max -digits 3
report_worst_slack -max
report_worst_slack -min
report_tns -max
EOF

set +e
sta /tmp/xsc_sta.tcl 2>&1 | tee /tmp/xsc_sta_log.txt
STA_EXIT=$?
set -e

# --- Extract numbers ---
echo "=== XSC stat (last Printing statistics block) ==="
grep -n 'Printing statistics' /tmp/xsc_synth_log.txt | tail -1 || true
grep -A 60 'Printing statistics' /tmp/xsc_synth_log.txt | tail -70 | head -55 || true

echo "=== Pico stat ==="
grep -A 60 'Printing statistics' /tmp/pico_synth_log.txt | tail -70 | head -55 || true

echo "=== STA exit: ${STA_EXIT} ==="
exit 0
