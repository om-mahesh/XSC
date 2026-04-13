set lib {/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/openlane/runs/xsc_run/tmp/synthesis/1-sky130_fd_sc_hd__tt_025C_1v80.no_pg.lib}
set rtl {/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl}
read_verilog -sv $rtl/include/xsc_pkg.sv
read_verilog -sv $rtl/sng_unit.sv
read_verilog -sv $rtl/scdot_unit.sv
read_verilog -sv $rtl/scwt_reg.sv
read_verilog -sv $rtl/scc_monitor.sv
read_verilog -sv $rtl/xsc_top.sv
hierarchy -top xsc_top -check
synth -top xsc_top -flatten
dfflibmap -liberty $lib
abc -liberty $lib -fast
stat -liberty $lib
write_verilog -noattr /tmp/xsc_mapped_host.v
