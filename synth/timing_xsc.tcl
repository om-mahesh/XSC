set SKY130_LIB "/opt/pdk/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
if {![file exists $SKY130_LIB]} {
    set SKY130_LIB "/home/om/.volare/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
}

read_liberty $SKY130_LIB
read_verilog xsc_netlist.v
link_design xsc_pcpi_wrapper

read_sdc xsc.sdc

report_checks -path_delay max -format full
report_checks -path_delay min -format full
report_wns
report_tns
report_power
