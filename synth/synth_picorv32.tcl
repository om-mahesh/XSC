# PicoRV32 baseline — same SKY130 flow (run from repo root after cloning picorv32/)
yosys -import

set SKY130_LIB "/home/om/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
if {![file exists $SKY130_LIB]} {
  puts "ERROR: SKY130 liberty not found"
  exit 1
}

read_verilog picorv32/picorv32.v
hierarchy -check -top picorv32
synth -top picorv32 -flatten

dfflibmap -liberty $SKY130_LIB
abc -liberty $SKY130_LIB -D 10000

opt_clean -purge
write_verilog -noattr synth/picorv32_synth.v
stat -liberty $SKY130_LIB
