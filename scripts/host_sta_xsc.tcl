read_liberty /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/openlane/runs/xsc_run/tmp/synthesis/trimmed.lib
read_verilog /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/synth_artifacts/xsc_mapped.v
link_design xsc_top
create_clock -period 10 [get_ports clk]
set all_in_ex_clk [remove_from_collection [all_inputs] [get_ports clk]]
set_input_delay 2 -clock clk $all_in_ex_clk
set_output_delay 2 -clock clk [all_outputs]
report_checks -path_delay max -digits 3
report_worst_slack -max
report_tns -max
