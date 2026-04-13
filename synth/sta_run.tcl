read_liberty /home/om/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
read_verilog /tmp/xsc_top_synth.v
link_design xsc_top
create_clock -name clk -period 10.0 [get_ports clk]
set_input_delay 2.0 -clock clk [get_ports {rst_n pcpi_valid pcpi_insn pcpi_rs1 pcpi_rs2}]
set_output_delay 2.0 -clock clk [all_outputs]
report_checks -path_delay max -digits 4
report_wns
report_tns
report_power
