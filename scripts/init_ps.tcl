# Initialize Zynq PS from XSCT
# Run this in XSCT (NOT Vivado) AFTER regular FPGA programming

set script_dir [file dirname [file normalize [info script]]]
set proj_root [file normalize "$script_dir/.."]
set ps7_init_file "$proj_root/scripts/vivado_proj/xsc_zybo_project.gen/sources_1/bd/zynq_bridge/ip/zynq_bridge_ps7_0_0/ps7_init.tcl"

puts "--- Starting PS7 Initialization in XSCT ---"

# Connect to the hardware target
if {[catch {connect} err]} {
    puts "Already connected or connection failed: $err"
}

# Select the ARM Cortex-A9 Core 0 target directly by name
# This is the standard way to select the PS core for ps7_init
targets -set -filter {name =~ "ARM Cortex-A9 MPCore #0"}
rst

if {![file exists $ps7_init_file]} {
    puts "ERROR: ps7_init.tcl not found at $ps7_init_file"
    puts "Checking for alternative path..."
    set ps7_init_file [glob -nocomplain "$proj_root/scripts/vivado_proj/xsc_zybo_project.gen/sources_1/bd/*/ip/*/ps7_init.tcl"]
    if {[llength $ps7_init_file] == 0} {
        puts "CRITICAL ERROR: ps7_init.tcl not found anywhere!"
        return
    }
}

source $ps7_init_file

if {[info procs ps7_init] eq ""} {
    puts "ERROR: ps7_init procedure not found in the sourced file."
    return
}

# Run the initialization
ps7_init
ps7_post_config

puts "--- PS7 UART & Clocks Initialized successfully ---"
puts "*****************************************************"
puts "Step 1: Open PuTTY on COM5 (115200, 8N1, Flow: None)."
puts "Step 2: Press the Reset Button (BTNR) on your board."
puts "*****************************************************"
