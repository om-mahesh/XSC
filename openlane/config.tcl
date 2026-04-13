set ::env(DESIGN_NAME) "xsc_pcpi_wrapper"
set ::env(PDK) "sky130A"
set ::env(STD_CELL_LIBRARY) "sky130_fd_sc_hd"

set ::env(VERILOG_FILES) "\
    $::env(DESIGN_DIR)/../rtl/xsc_pcpi_wrapper.v \
    $::env(DESIGN_DIR)/../rtl/scdot_unit.v \
    $::env(DESIGN_DIR)/../rtl/scc_monitor.v \
    $::env(DESIGN_DIR)/../rtl/sng_unit.v"

set ::env(CLOCK_PORT) "clk"
set ::env(CLOCK_PERIOD) "10.0"

set ::env(FP_SIZING) "absolute"
set ::env(DIE_AREA) "0 0 600 600"
set ::env(CORE_AREA) "20 20 580 580"
set ::env(PL_TARGET_DENSITY) "0.40"

set ::env(RUN_CTS) 1
set ::env(RUN_DRT) 1
set ::env(RUN_LVS) 1
set ::env(RUN_MAGIC_DRC) 1
