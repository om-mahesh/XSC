read_verilog ../rtl/xsc_pcpi_wrapper.v
read_verilog ../rtl/scc_monitor.v
read_verilog ../rtl/scdot_unit.v
read_verilog ../rtl/sng_unit.v
synth_design -top xsc_pcpi_wrapper -part xc7z010clg400-1 -mode out_of_context
report_utilization -file utilization_ooc.txt
report_timing_summary -file timing_ooc.txt
report_power -file power_ooc.txt
