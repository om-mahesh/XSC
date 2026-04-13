$(info INFO: Starting SCC Monitor cocotb testbench build)

SIM ?= icarus
export PYTHONPATH := $(abspath ..)
TOPLEVEL = scc_monitor
MODULE = tb_scc_monitor
VERILOG_SOURCES = $(PWD)/../../rtl/scc_monitor.sv

COCOTB_HDL_TIMEUNIT = 1ns
COCOTB_HDL_TIMEPRECISION = 1ps

include $(shell cocotb-config --makefiles)/Makefile.sim

clean::
	rm -rf __pycache__ results.xml *.vcd *.fst
