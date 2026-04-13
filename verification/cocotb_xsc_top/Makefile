$(info INFO: Starting XSC Top-level cocotb testbench build)

SIM ?= icarus
export PYTHONPATH := $(abspath ..)
TOPLEVEL = xsc_top
MODULE = tb_xsc_top
VERILOG_SOURCES = \
	$(PWD)/../../rtl/include/xsc_pkg.sv \
	$(PWD)/../../rtl/sng_unit.sv \
	$(PWD)/../../rtl/scc_monitor.sv \
	$(PWD)/../../rtl/scdot_unit.sv \
	$(PWD)/../../rtl/scwt_reg.sv \
	$(PWD)/../../rtl/xsc_top.sv

COCOTB_HDL_TIMEUNIT = 1ns
COCOTB_HDL_TIMEPRECISION = 1ps

include $(shell cocotb-config --makefiles)/Makefile.sim

clean::
	rm -rf __pycache__ results.xml *.vcd *.fst
