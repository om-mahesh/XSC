# Ultra-Robust Vivado Script for Zybo Z7010
# Uses manual net connections for AXI Interconnect to Zynq Bridge

set project_name "xsc_zybo_project"
set project_dir  "./vivado_proj"
create_project -force $project_name $project_dir -part xc7z010clg400-1

# Add RTL Sources
set script_dir [file dirname [file normalize [info script]]]
set proj_root [file normalize "$script_dir/.."]

add_files "$proj_root/rtl/picorv32.v"
add_files "$proj_root/rtl/sng_unit.v"
add_files "$proj_root/rtl/scc_monitor.v"
add_files "$proj_root/rtl/scdot_unit.v"
add_files "$proj_root/rtl/xsc_pcpi_wrapper.v"
add_files "$proj_root/rtl/system_top.v"
add_files "$proj_root/sw/firmware.hex"

# ----------------------------------------------------------------------------
# Create Block Design
# ----------------------------------------------------------------------------
create_bd_design "zynq_bridge"
set ps7 [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 ps7_0]

# Configure PS7
set_property -dict [list \
  CONFIG.PCW_USE_S_AXI_GP0 {1} \
  CONFIG.PCW_UART1_PERIPHERAL_ENABLE {1} \
  CONFIG.PCW_UART1_UART1_IO {MIO 48 .. 49} \
  CONFIG.PCW_EN_CLK0_PORT {1} \
  CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ {100} \
  CONFIG.PCW_QSPI_PERIPHERAL_ENABLE {0} \
  CONFIG.PCW_SD0_PERIPHERAL_ENABLE {0} \
  CONFIG.PCW_USE_FABRIC_INTERRUPT {0} \
] $ps7
apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 -config {make_external "FIXED_IO, DDR" Master "Disable" Slave "Disable" } $ps7

# Add AXI Interconnect
set interconnect [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect:2.1 axi_interconnect_0]
set_property -dict [list CONFIG.NUM_MI {1} CONFIG.NUM_SI {1}] $interconnect

# Manual Interface Port for PicoRV32 AXI4
create_bd_intf_port -mode Slave -vlnv xilinx.com:interface:aximm_rtl:1.0 S_AXI_GP0_0
connect_bd_intf_net [get_bd_intf_ports S_AXI_GP0_0] [get_bd_intf_pins axi_interconnect_0/S00_AXI]

# Connection to PS7
connect_bd_intf_net [get_bd_intf_pins axi_interconnect_0/M00_AXI] [get_bd_intf_pins ps7_0/S_AXI_GP0]

# Export FCLK_CLK0 as ps_clk
create_bd_port -dir O -type clk ps_clk
connect_bd_net [get_bd_pins ps7_0/FCLK_CLK0] [get_bd_ports ps_clk]

# Connect FCLK_CLK0 to all internal AXI and Interconnect clocks (Synchronous 100MHz)
connect_bd_net [get_bd_pins ps7_0/S_AXI_GP0_ACLK] [get_bd_pins ps7_0/FCLK_CLK0]
connect_bd_net [get_bd_pins ps7_0/M_AXI_GP0_ACLK] [get_bd_pins ps7_0/FCLK_CLK0]
connect_bd_net [get_bd_pins axi_interconnect_0/ACLK] [get_bd_pins ps7_0/FCLK_CLK0]
connect_bd_net [get_bd_pins axi_interconnect_0/S00_ACLK] [get_bd_pins ps7_0/FCLK_CLK0]
connect_bd_net [get_bd_pins axi_interconnect_0/M00_ACLK] [get_bd_pins ps7_0/FCLK_CLK0]

# Reset (Invert active-high button for active-low ARESETN)
create_bd_port -dir I -type rst reset_btn
set_property CONFIG.POLARITY ACTIVE_HIGH [get_bd_ports reset_btn]
create_bd_cell -type ip -vlnv xilinx.com:ip:util_vector_logic:2.0 reset_inv
set_property -dict [list CONFIG.C_SIZE {1} CONFIG.C_OPERATION {not}] [get_bd_cells reset_inv]
connect_bd_net [get_bd_ports reset_btn] [get_bd_pins reset_inv/Op1]
connect_bd_net [get_bd_pins reset_inv/Res] [get_bd_pins axi_interconnect_0/ARESETN]
connect_bd_net [get_bd_pins reset_inv/Res] [get_bd_pins axi_interconnect_0/S00_ARESETN]
connect_bd_net [get_bd_pins reset_inv/Res] [get_bd_pins axi_interconnect_0/M00_ARESETN]

# Addressing
assign_bd_address [get_bd_addr_segs {ps7_0/S_AXI_GP0/GP0_IOP }]
assign_bd_address [get_bd_addr_segs {ps7_0/S_AXI_GP0/GP0_DDR_LOWOCM }]

# Save and Generate
save_bd_design
validate_bd_design
generate_target all [get_files  $project_dir/$project_name.srcs/sources_1/bd/zynq_bridge/zynq_bridge.bd]
make_wrapper -files [get_files $project_dir/$project_name.srcs/sources_1/bd/zynq_bridge/zynq_bridge.bd] -top
add_files -norecurse $project_dir/$project_name.gen/sources_1/bd/zynq_bridge/hdl/zynq_bridge_wrapper.v

# Add XDC Constraints
add_files -fileset constrs_1 "$proj_root/scripts/xsc_zybo.xdc"

# Set Top Module
set_property top system_top [current_fileset]

# Run Implementation
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1

# Reports
open_run impl_1
report_utilization -file ./vivado_proj/utilization_report.txt
report_timing_summary -file ./vivado_proj/timing_report.txt
report_power -file ./vivado_proj/power_report.txt

puts "Zynq-Bridge Bitstream Ready! Build Complete."
