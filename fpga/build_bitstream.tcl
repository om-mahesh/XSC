# Windows: run from Vivado Tcl shell with fpga as cwd, or:
#   vivado -mode batch -source build_bitstream.tcl
set script_dir [file dirname [file normalize [info script]]]
cd $script_dir
open_project [file join $script_dir vivado_xsc xsc_zybo.xpr]

reset_run synth_1
reset_run impl_1

launch_runs synth_1 -jobs 4
wait_on_run synth_1

launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1

open_run impl_1
set rptdir [file join $script_dir vivado_xsc reports]
file mkdir $rptdir
report_utilization -file [file join $rptdir utilization.rpt]
report_timing_summary -file [file join $rptdir timing_summary.rpt]

set impl_dir [get_property DIRECTORY [get_runs impl_1]]
puts "Bitstream: [file join $impl_dir picorv32_zybo_pl_top.bit]"
