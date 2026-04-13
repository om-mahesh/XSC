# Program FPGA bitstream from Vivado Tcl Console
# Run this in Vivado Tcl Console first

set script_dir [file dirname [file normalize [info script]]]
set proj_root [file normalize "$script_dir/.."]
set bit_file "$proj_root/scripts/vivado_proj/xsc_zybo_project.runs/impl_1/system_top.bit"

puts "--- Starting FPGA Programming Flow (Vivado) ---"

catch { open_hw_manager }
catch { connect_hw_server -quiet }
catch { open_hw_target -quiet }

set device [get_hw_devices -quiet xc7z010_1]
if {$device eq ""} {
    puts "ERROR: xc7z010_1 not found. Ensure board is connected."
    return
}

if {![file exists $bit_file]} {
    puts "ERROR: Bitfile not found at $bit_file"
    return
}

current_hw_device $device
set_property PROGRAM.FILE $bit_file $device
program_hw_devices $device

puts "--- FPGA Programmed Successfully ---"
puts "ACTION REQUIRED: Now open XSCT and run: source $script_dir/init_ps.tcl"
