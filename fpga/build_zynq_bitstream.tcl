# vivado -mode batch -source build_zynq_bitstream.tcl   (cwd: fpga/)
set script_dir [file dirname [file normalize [info script]]]
cd $script_dir
open_project [file join $script_dir vivado_xsc_zynq xsc_zybo_zynq.xpr]

reset_run synth_1
reset_run impl_1

launch_runs synth_1 -jobs 4
wait_on_run synth_1

launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1

open_run impl_1
set rptdir [file join $script_dir vivado_xsc_zynq reports]
file mkdir $rptdir
report_utilization -file [file join $rptdir utilization.rpt]
report_timing_summary -file [file join $rptdir timing_summary.rpt]

set impl_dir [get_property DIRECTORY [get_runs impl_1]]
puts "Zynq bitstream: [file join $impl_dir zynq_xsc_system_top.bit]"
