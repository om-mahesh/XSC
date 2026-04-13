# OpenSTA — post-synthesis xsc_top (10 ns = 100 MHz)
# Run from repository root: /tmp/OpenSTA/build/sta synth/sta.tcl | tee synth/sta_report.txt

set sta_home [file dirname [file normalize [info script]]]
set root [file normalize [file join $sta_home ..]]

set SKY130_LIB {/home/om/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib}
set NETLIST [file join $root synth xsc_top_synth.v]

read_liberty $SKY130_LIB
read_verilog $NETLIST
link_design xsc_top

create_clock -name clk -period 10.0 [get_ports clk]

# Exclude clock from IO delays (virtual 2 ns budget on data IO)
set non_clk_inputs [delete_from_collection [all_inputs] [get_ports clk]]
set_input_delay 2.0 -clock clk $non_clk_inputs
set_output_delay 2.0 -clock clk [all_outputs]

report_checks -path_delay max -digits 4
report_wns
report_tns
report_power
