SIM := icarus
TOPLEVEL_LANG := verilog
COCOTB_TOPLEVEL := channel
COCOTB_TEST_MODULES := test_channel
COCOTB_HDL_TIMEPRECISION := 1fs
VERILOG_SOURCES := ../rtl/tmds_encoder.v ../rtl/tmds_serializer.v channel.v
include $(shell cocotb-config --makefiles)/Makefile.sim

# Every spec row must carry an explicit ratification status (spec section 0).
sim: spec-status tx-drv

.PHONY: spec-status
spec-status:
	python3 -I $(CURDIR)/test_spec_status.py

# The output-path bench's stimulus, grid, reduction, grading and record tables.
# Pure Python: needs neither a simulator nor a PDK.
.PHONY: tx-drv
tx-drv:
	python3 -I $(CURDIR)/test_tx_drv.py

# CI exercises D1 on the pinned RTL without needing synthesis tools or a PDK.
all: d1-rtl

# Force a fresh compilation and require a report written after all comparisons.
# cocotb itself can return success when a filter skips the only test.
define run_d1
	$(RM) sim_build/$@/pairs.txt
	$(MAKE) -B sim COCOTB_TOPLEVEL=tmds_encoder COCOTB_TEST_MODULES=test_d1 \
		SIM_BUILD=sim_build/$@ COCOTB_RESULTS_FILE=sim_build/$@/results.xml \
		VERILOG_SOURCES="$(1)"
	test -s sim_build/$@/pairs.txt
endef

CELL_DIR := $(PDK_ROOT)/ihp-sg13g2/libs.ref/sg13g2_stdcell/verilog
GATES := flow/encoder/tmds_encoder_synth.v

.PHONY: d1 d1-rtl d1-gates
d1: d1-rtl d1-gates
	cmp sim_build/d1-rtl/pairs.txt sim_build/d1-gates/pairs.txt

d1-rtl:
	cd .. && sha256sum -c rtl/SHA256SUMS
	$(call run_d1,../rtl/tmds_encoder.v)

d1-gates:
	@test -n "$(PDK_ROOT)" || { echo 'Set PDK_ROOT as in flow/README.md' >&2; exit 1; }
	cd .. && klt synthesize flow/encoder/request.json --pdk ihp-sg13g2 \
		--check flow/encoder/synthesis.json --netlist $(GATES)
	cd "$(CELL_DIR)" && sha256sum -c "$(CURDIR)/../flow/encoder/models.sha256"
	$(call run_d1,$(CELL_DIR)/sg13g2_udp.v $(CELL_DIR)/sg13g2_stdcell.v ../$(GATES))
