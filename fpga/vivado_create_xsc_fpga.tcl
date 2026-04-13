# Pure RTL project for Zybo Z7010 — XSC v2 + PicoRV32
# Usage: vivado -mode batch -source vivado_create_xsc_fpga.tcl
# Or: source this file from Vivado Tcl console.

set script_dir [file normalize [file dirname [info script]]]
set rtl_dir    [file normalize "$script_dir/../rtl"]
# Workspace is Desktop/Xsc/fpga — repo parent is Desktop (sibling to picorv32/)
set desktop    [file normalize "$script_dir/../.."]
set picorv32_v [file normalize "$desktop/picorv32/picorv32.v"]

set proj_name "xsc_fpga"
# Creates $script_dir/xsc_fpga.xpr and $script_dir/xsc_fpga.runs/ (matches STEP 7 paths)
create_project -force $proj_name $script_dir -part xc7z010clg400-1
set_property target_language Verilog [current_project]
set_property default_lib work [current_project]

set src_files [list \
  [file normalize "$rtl_dir/include/xsc_pkg.sv"] \
  [file normalize "$rtl_dir/sng_unit.sv"] \
  [file normalize "$rtl_dir/scc_monitor.sv"] \
  [file normalize "$rtl_dir/scdot_unit.sv"] \
  [file normalize "$rtl_dir/scwt_reg.sv"] \
  [file normalize "$rtl_dir/xsc_top.sv"] \
  [file normalize "$script_dir/picorv32_xsc_top.v"] \
  $picorv32_v \
]

add_files -norecurse -fileset sources_1 $src_files

foreach f [get_files *.sv] {
  set_property file_type SystemVerilog $f
}

set xdc_file [file normalize "$script_dir/zybo_z7010.xdc"]
add_files -fileset constrs_1 $xdc_file

set_property top picorv32_xsc_top [current_fileset]
update_compile_order -fileset sources_1

puts "Created project: $script_dir/$proj_name.xpr"
puts "Top: picorv32_xsc_top"
puts "Ensure firmware.hex exists in $script_dir before synth (BRAM init)."
