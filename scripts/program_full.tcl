# Standard Programming and PS7 Initialization Script for Zybo Z7
# Usage: open Vivado Tcl Console, then: source scripts/program_full.tcl

set script_dir [file dirname [file normalize [info script]]]
set proj_root [file normalize "$script_dir/.."]
set bit_file "$proj_root/scripts/vivado_proj/xsc_zybo_project.runs/impl_1/system_top.bit"

puts "--- Starting Hardware Programming Flow ---"

# 1. Connect and Program FPGA
# Use catch to suppress errors if manager or server is already open
catch { open_hw_manager }
puts "Hardware Manager open."

catch { connect_hw_server -quiet }
puts "Connected to hw_server."

catch { open_hw_target -quiet }
puts "Hardware target opened."

# Find the device
set device ""
catch { set device [get_hw_devices -quiet xc7z010_1] }

if { $device == "" } {
    puts "ERROR: xc7z010_1 not found. Please ensure the board is connected and powered on."
    return
}

# Ensure the bit file exists
if {![file exists $bit_file]} {
    puts "ERROR: Bitfile not found at $bit_file"
    puts "Please ensure you have run the bitstream generation successfully."
    return
}

puts "Programming device $device with $bit_file..."
set_property PROGRAM.FILE $bit_file $device
program_hw_devices $device
puts "--- FPGA Programmed Successfully ---"

# 2. Skip PS7 Initialization in Vivado (It must be run in XSCT!)
puts "--- FPGA Programmed Successfully ---"
puts "NOTE: You MUST run ps7_init from XSCT, not Vivado Tcl!"
puts "Please open XSCT and run the following commands:"
puts "xsct% connect"
puts "xsct% targets -set -filter {name =~ \"ARM Cortex-A9 MPCore #0*\"}"
puts "xsct% stop"
puts "xsct% source $search_path"
puts "xsct% ps7_init"
puts "xsct% ps7_post_config"
puts "xsct% con"

puts "*****************************************************"
puts "Success! Please open Putty (COM5, 115200, Flow: None)."
puts "Then press the Reset Button (BTNR) on your board."
puts "*****************************************************"
