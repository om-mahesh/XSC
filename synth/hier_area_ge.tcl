# Per-block chip area for paper fig4 (GE = um2 / 4.14).
yosys -import

set SKY130_LIB "/home/om/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
if {![file exists $SKY130_LIB]} {
  set SKY130_LIB "/home/om/.volare/volare/sky130/versions/0fe599b2afb6708d281543108caf8310912f54af/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
}
if {![file exists $SKY130_LIB]} {
  puts stderr "ERROR: Set SKY130_LIB to sky130_fd_sc_hd__tt_025C_1v80.lib"
  exit 1
}

proc map_one {name} {
  variable SKY130_LIB
  design -reset
  read_verilog -sv rtl/include/xsc_pkg.sv
  read_verilog -sv rtl/${name}.sv
  hierarchy -top $name
  synth -top $name -flatten
  dfflibmap -liberty $SKY130_LIB
  abc -liberty $SKY130_LIB -D 10000
  stat -liberty $SKY130_LIB
}

map_one sng_unit

map_one scc_monitor

map_one scdot_unit

map_one scwt_reg
