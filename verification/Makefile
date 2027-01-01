SIM := icarus
TOPLEVEL_LANG := verilog
COCOTB_TOPLEVEL := channel
COCOTB_TEST_MODULES := test_channel
COCOTB_HDL_TIMEPRECISION := 1fs
VERILOG_SOURCES := ../rtl/tmds_encoder.v ../rtl/tmds_serializer.v channel.v
include $(shell cocotb-config --makefiles)/Makefile.sim

# Every spec row must carry an explicit ratification status (spec section 0).
sim: spec-status

.PHONY: spec-status
spec-status:
	python3 -I $(CURDIR)/test_spec_status.py
