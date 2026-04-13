# XSCT Script to Initialize Zybo Z7 (Target-Name Fix)
# Run with: xsct scripts/setup_board.tcl

connect
puts "Connected to Hardware Server."

# Select ARM Core #0 for initialization
# On Zybo, this is usually target 2
targets -set -nocase -filter {name =~ "*Cortex-A9 MPCore #0*"}
puts "Targeting ARM Cortex-A9 #0..."

# Unlock the SLCR (System Level Control Registers)
mwr 0xF8000008 0xDF0D

# Source the auto-generated init script
source ./vivado_proj/xsc_zybo_project.gen/sources_1/bd/zynq_bridge/ip/zynq_bridge_ps7_0_0/ps7_init.tcl
puts "Running ps7_init..."
ps7_init
ps7_post_config

# Program the FPGA bitstream
puts "Programming FPGA bitstream..."
targets -set -nocase -filter {name =~ "*xc7z010*"}
fpga "./vivado_proj/xsc_zybo_project.runs/impl_1/system_top.bit"

puts "--------------------------------------------------------"
puts "Board Setup Complete! Zybo USB-UART is now ACTIVE."
puts "Open PuTTY (COM5, 115200) and press Reset (BTN0) to start."
puts "--------------------------------------------------------"
exit
