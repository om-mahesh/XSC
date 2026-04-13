# Re-run implementation + bitstream after XDC timing change (no resynth)
set script_dir [file dirname [file normalize [info script]]]
cd $script_dir
open_project [file join $script_dir vivado_xsc xsc_zybo.xpr]
reset_run impl_1
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
set rptdir [file join $script_dir vivado_xsc reports]
file mkdir $rptdir
open_run impl_1
report_timing_summary -file [file join $rptdir timing_summary.rpt]
puts "Bitstream: [file join [get_property DIRECTORY [get_runs impl_1]] picorv32_top.bit]"
