# Program xc7z010 PL from Vivado Hardware Manager Tcl (after open_hw + connect_hw_server)
# open_hw
# connect_hw_server
# open_hw_target
# source program_device.tcl
set script_root [file dirname [file normalize [info script]]]
set bit [get_files -quiet picorv32_zybo_pl_top.bit]
if {$bit eq ""} {
  set bit [file join $script_root vivado_xsc xsc_zybo.runs impl_1 picorv32_zybo_pl_top.bit]
}
if {![file exists $bit]} {
  set bit [file join $script_root vivado_xsc xsc_zybo.runs impl_1 picorv32_top.bit]
}
if {![file exists $bit]} {
  set bitzy [file join $script_root vivado_xsc_zynq xsc_zybo_zynq.runs impl_1 zynq_xsc_system_top.bit]
  if {[file exists $bitzy]} { set bit $bitzy }
}
set_property PROGRAM.FILE $bit [get_hw_devices xc7z010_1]
program_hw_devices [get_hw_devices xc7z010_1]
