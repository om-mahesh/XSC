# After implementation: export fixed XSA (bitstream included) for Vitis.
# vivado -mode batch -source export_xsa.tcl  (cwd: fpga/)
set script_dir [file dirname [file normalize [info script]]]
cd $script_dir
open_project [file join $script_dir vivado_xsc_zynq xsc_zybo_zynq.xpr]
file mkdir [file join $script_dir export]
write_hw_platform -fixed -include_bit -force \
  -file [file join $script_dir export xsc_zynq.xsa]
puts "Wrote [file join $script_dir export xsc_zynq.xsa]"
