# XSC v2 — Yosys synthesis to SKY130 HD (run from repository root: yosys synth/synth_xsc.tcl)
yosys -import

set SKY130_LIB "/home/om/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
if {![file exists $SKY130_LIB]} {
  puts "ERROR: Set SKY130_LIB to your sky130_fd_sc_hd__tt_025C_1v80.lib path"
  exit 1
}

read_verilog -sv rtl/include/xsc_pkg.sv
read_verilog -sv rtl/sng_unit.sv
read_verilog -sv rtl/scc_monitor.sv
read_verilog -sv rtl/scdot_unit.sv
read_verilog -sv rtl/scwt_reg.sv
read_verilog -sv rtl/xsc_top.sv

hierarchy -check -top xsc_top
synth -top xsc_top -flatten

dfflibmap -liberty $SKY130_LIB
# Fix A (retry): full ABC delay-driven map — paths still >>10 ns with -fast on SCDOT cone
abc -liberty $SKY130_LIB -D 10000

opt_clean -purge
write_verilog -noattr synth/xsc_top_synth.v
stat -liberty $SKY130_LIB
