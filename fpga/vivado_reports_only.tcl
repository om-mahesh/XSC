set script_dir [file normalize [file dirname [info script]]]
open_project [file normalize "$script_dir/xsc_fpga.xpr"]
open_run impl_1
report_utilization -file [file normalize "$script_dir/utilization.txt"]
report_timing_summary -file [file normalize "$script_dir/timing.txt"]
puts "Wrote utilization.txt and timing.txt"
