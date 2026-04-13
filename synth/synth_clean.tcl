# Clean synthesis: division-free SCC (no isqrt) — run from repo root: yosys synth/synth_clean.tcl
yosys -import

set SKY130_LIB "/usr/share/yosys/techlibs/sky130/sky130_fd_sc_hd__tt_025C_1v80.lib"
if {![file exists $SKY130_LIB]} {
  set SKY130_LIB "/home/om/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
}
if {![file exists $SKY130_LIB]} {
  puts "ERROR: sky130_fd_sc_hd__tt_025C_1v80.lib not found; install sky130 or set SKY130_LIB"
  exit 1
}
puts "Using liberty: $SKY130_LIB"

read_verilog -sv rtl/include/xsc_pkg.sv
read_verilog -sv rtl/sng_unit.sv
read_verilog -sv rtl/scdot_unit.sv
read_verilog -sv rtl/scwt_reg.sv
read_verilog -sv rtl/scc_monitor.sv
read_verilog -sv rtl/xsc_top.sv

hierarchy -check -top xsc_top
synth -top xsc_top -flatten
dfflibmap -liberty $SKY130_LIB
abc -liberty $SKY130_LIB -D 10000
stat -liberty $SKY130_LIB
write_verilog -noattr synth/xsc_mapped.v
