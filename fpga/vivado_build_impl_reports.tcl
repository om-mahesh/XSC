# After opening xsc_fpga project — synth, impl, reports, bitstream
# Usage: open_project .../xsc_fpga.xpr then: source vivado_build_impl_reports.tcl

set fpga_dir [file normalize [file dirname [info script]]]

set_property top picorv32_xsc_top [current_fileset]
launch_runs synth_1 -jobs 4
wait_on_run synth_1
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1

open_run impl_1
report_utilization -file [file normalize "$fpga_dir/utilization.txt"]
report_timing_summary -file [file normalize "$fpga_dir/timing.txt"]

puts "Reports written to $fpga_dir/utilization.txt and timing.txt"
puts "Bitstream: $fpga_dir/xsc_fpga.runs/impl_1/picorv32_xsc_top.bit"
