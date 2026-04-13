# Vivado 2024.x — create XSC + PicoRV32 PL project (Zybo Z7-10)
# Usage (from fpga/): vivado -mode batch -source create_project.tcl
set script_dir [file dirname [file normalize [info script]]]
set root [file normalize [file join $script_dir ..]]

cd $script_dir

create_project -force xsc_zybo ./vivado_xsc -part xc7z010clg400-1

read_verilog -sv [file join $root rtl/include/xsc_pkg.sv]
read_verilog -sv [file join $root rtl/sng_unit.sv]
read_verilog -sv [file join $root rtl/scc_monitor.sv]
read_verilog -sv [file join $root rtl/scdot_unit.sv]
read_verilog -sv [file join $root rtl/scwt_reg.sv]
read_verilog -sv [file join $root rtl/xsc_top.sv]
read_verilog    [file join $root picorv32/picorv32.v]
read_verilog    [file join $root picorv32/picosoc/simpleuart.v]
read_verilog    [file join $script_dir picorv32_top.v]
read_verilog    [file join $script_dir picorv32_zybo_pl_top.v]

add_files -fileset constrs_1 [file join $script_dir xsc.xdc]

set_property top picorv32_zybo_pl_top [current_fileset]
set_property source_mgmt_mode None [current_project]

update_compile_order -fileset sources_1

puts "Project created at [get_property directory [current_project]]. Next: launch synthesis/implementation or source build_bitstream.tcl"
