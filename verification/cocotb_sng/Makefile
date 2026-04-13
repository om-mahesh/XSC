$(info INFO: Starting SNG Unit cocotb testbench build)

SIM ?= icarus
export PYTHONPATH := $(abspath ..)
TOPLEVEL = sng_unit
MODULE = tb_sng_unit
VERILOG_SOURCES = $(PWD)/../../rtl/sng_unit.sv

COCOTB_HDL_TIMEUNIT = 1ns
COCOTB_HDL_TIMEPRECISION = 1ps

include $(shell cocotb-config --makefiles)/Makefile.sim

clean::
	rm -rf __pycache__ results.xml *.vcd *.fst
