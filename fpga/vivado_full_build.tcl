# Create project (if new), synth, impl, bitstream, utilization + timing reports
set script_dir [file normalize [file dirname [info script]]]
cd $script_dir

if {![file exists [file normalize "$script_dir/xsc_fpga.xpr"]]} {
  source [file normalize "$script_dir/vivado_create_xsc_fpga.tcl"]
} else {
  open_project [file normalize "$script_dir/xsc_fpga.xpr"]
}

set_property top picorv32_xsc_top [current_fileset]
update_compile_order -fileset sources_1

launch_runs synth_1 -jobs 4
wait_on_run synth_1
set synth_status [get_property PROGRESS [get_runs synth_1]]
set synth_state [get_property STATUS [get_runs synth_1]]
if {$synth_state != "synth_design Complete!"} {
  error "Synthesis failed: $synth_state"
}

launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
set impl_state [get_property STATUS [get_runs impl_1]]
if {$impl_state != "write_bitstream Complete!"} {
  error "Implementation failed: $impl_state"
}

open_run impl_1
report_utilization -file [file normalize "$script_dir/utilization.txt"]
report_timing_summary -file [file normalize "$script_dir/timing.txt"]

puts "DONE: bitstream and reports in $script_dir"
