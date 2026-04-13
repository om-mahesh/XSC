# Vivado 2024.x — Zynq PS + USB UART (MIO 48/49) + AXI GPIO bridge to PL
# PC tests via onboard COM; PL runs picorv32_top (PicoRV32 + XSC).
#
# Run from fpga/:  vivado -mode batch -source create_zynq_project.tcl
#
# If you see ERROR [Project 1-161] Failed to remove ... xsc_zybo_zynq.runs:
#   Close *all* Vivado instances (GUI + any batch shells) — that folder is locked.
#   Pause OneDrive sync on fpga/vivado_xsc_zynq if files stay busy on Windows.
#
set script_dir [file dirname [file normalize [info script]]]
set root [file normalize [file join $script_dir ..]]
cd $script_dir

set proj_name xsc_zybo_zynq
set proj_dir [file join $script_dir vivado_xsc_zynq]

create_project -force $proj_name $proj_dir -part xc7z010clg400-1

# Zybo Z7-10 board_part (enables apply_board_preset DDR / MIO). Try common Digilent rev strings.
proc try_zybo_board_part {} {
  foreach bp {
      digilentinc.com:zybo-z7-10:part0:1.2
      digilentinc.com:zybo-z7-10:part0:A.0
      digilentinc.com:zybo-z7-10:part0:1.1
      digilentinc.com:zybo-z7-10:part0:1.0
  } {
    if {![catch {set_property board_part $bp [current_project]}]} {
      puts "INFO: board_part = $bp"
      return 1
    }
  }
  puts "WARNING: No Digilent Zybo Z7-10 board_part found in this Vivado install."
  puts "WARNING: Install board files: https://github.com/Digilent/vivado-boards (see README for copy path)."
  puts "WARNING: PS7 apply_board_preset will not apply DDR; fix PS7 in BD GUI or install boards and re-run."
  return 0
}
try_zybo_board_part

# ---------------------------------------------------------------------------
# RTL (same PicoRV32 + XSC stack as PL-only flow)
# ---------------------------------------------------------------------------
read_verilog -sv [file join $root rtl/include/xsc_pkg.sv]
read_verilog -sv [file join $root rtl/sng_unit.sv]
read_verilog -sv [file join $root rtl/scc_monitor.sv]
read_verilog -sv [file join $root rtl/scdot_unit.sv]
read_verilog -sv [file join $root rtl/scwt_reg.sv]
read_verilog -sv [file join $root rtl/xsc_top.sv]
read_verilog    [file join $root picorv32/picorv32.v]
read_verilog    [file join $root picorv32/picosoc/simpleuart.v]
read_verilog    [file join $root rtl xsc_hil_csr_axil.v]
read_verilog    [file join $script_dir picorv32_top.v]
read_verilog    [file join $script_dir zynq_xsc_system_top.v]

add_files [file join $script_dir firmware.mem]

# ---------------------------------------------------------------------------
# Block design: PS7 + M_AXI_GP0 + external AXI4-Lite (xsc_hil_csr_axil in RTL top)
# ---------------------------------------------------------------------------
create_bd_design xsc_ps_pl

create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 processing_system7_0

apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
  -config {apply_board_preset {1} make_external {FIXED_IO,DDR} Master {Disable} Slave {Disable}} \
  [get_bd_cells processing_system7_0]

set_property -dict [list \
  CONFIG.PCW_EN_CLK0_PORT {1} \
  CONFIG.PCW_USE_M_AXI_GP0 {1} \
  CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ {50} \
  CONFIG.PCW_UART0_PERIPHERAL_ENABLE {0} \
  CONFIG.PCW_UART1_PERIPHERAL_ENABLE {1} \
  CONFIG.PCW_UART1_UART1_IO {MIO 48 .. 49} \
] [get_bd_cells processing_system7_0]

create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect:2.1 axi_interconnect_0
set_property -dict [list CONFIG.NUM_MI {1}] [get_bd_cells axi_interconnect_0]

connect_bd_intf_net [get_bd_intf_pins processing_system7_0/M_AXI_GP0] [get_bd_intf_pins axi_interconnect_0/S00_AXI]

# Must be Master: M00_AXI is a master; Slave mode is only for "PS as slave" style ports.
create_bd_intf_port -mode Master -vlnv xilinx.com:interface:aximm_rtl:1.0 S_AXI_HIL
connect_bd_intf_net [get_bd_intf_pins axi_interconnect_0/M00_AXI] [get_bd_intf_ports S_AXI_HIL]
# Default AXI port FREQ_HZ is 100 MHz; must match FCLK0 / GP0 (BD 41-237).
set fclk_mhz [get_property CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ [get_bd_cells processing_system7_0]]
if {$fclk_mhz eq ""} { set fclk_mhz 50 }
set fclk_hz [expr {int(double($fclk_mhz) * 1e6)}]
set_property CONFIG.FREQ_HZ $fclk_hz [get_bd_intf_ports S_AXI_HIL]

# Clocks / resets
connect_bd_net [get_bd_pins processing_system7_0/FCLK_CLK0] [get_bd_pins processing_system7_0/M_AXI_GP0_ACLK]
connect_bd_net [get_bd_pins processing_system7_0/FCLK_CLK0] [get_bd_pins axi_interconnect_0/ACLK]
connect_bd_net [get_bd_pins processing_system7_0/FCLK_CLK0] [get_bd_pins axi_interconnect_0/S00_ACLK]
connect_bd_net [get_bd_pins processing_system7_0/FCLK_CLK0] [get_bd_pins axi_interconnect_0/M00_ACLK]

connect_bd_net [get_bd_pins processing_system7_0/FCLK_RESET0_N] [get_bd_pins axi_interconnect_0/ARESETN]
connect_bd_net [get_bd_pins processing_system7_0/FCLK_RESET0_N] [get_bd_pins axi_interconnect_0/S00_ARESETN]
connect_bd_net [get_bd_pins processing_system7_0/FCLK_RESET0_N] [get_bd_pins axi_interconnect_0/M00_ARESETN]

create_bd_port -dir O -type clk pl_fclk
connect_bd_net [get_bd_pins processing_system7_0/FCLK_CLK0] [get_bd_ports pl_fclk]
# Tie exported AXI clock domain to exported FCLK (BD 41-2559).
set_property CONFIG.ASSOCIATED_BUSIF S_AXI_HIL [get_bd_ports pl_fclk]

assign_bd_address
validate_bd_design
save_bd_design

set bd_file [get_files xsc_ps_pl.bd]
generate_target all $bd_file
make_wrapper -files $bd_file -top
set wrapper [file join $proj_dir ${proj_name}.gen sources_1 bd xsc_ps_pl hdl xsc_ps_pl_wrapper.v]
add_files -norecurse $wrapper

set_property top zynq_xsc_system_top [current_fileset]
add_files -fileset constrs_1 [file join $script_dir xsc_zynq.xdc]

set_property source_mgmt_mode None [current_project]
update_compile_order -fileset sources_1

puts "Created $proj_dir/$proj_name.xpr"
puts "Top: zynq_xsc_system_top (BD: xsc_ps_pl, PS UART1 @ MIO 48-49, S_AXI_HIL -> xsc_hil_csr_axil)"
puts "Next: source build_zynq_bitstream.tcl  then export hardware to Vitis for ps_bridge."
