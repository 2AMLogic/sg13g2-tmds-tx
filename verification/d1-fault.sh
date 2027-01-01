#!/usr/bin/env bash
# Negative controls for D1. Re-map a faulty source, keeping both pins intact.
set -euo pipefail
cd "$(dirname "$0")/.."
cells="${PDK_ROOT:?Set PDK_ROOT as in flow/README.md}/ihp-sg13g2/libs.ref/sg13g2_stdcell/verilog"
scratch=flow/build/d1-fault
mkdir -p "$scratch/flow/encoder" "$scratch/rtl"
cp flow/encoder/request.json "$scratch/flow/encoder/"
sed 's/: same_sign;/: ~same_sign;/' rtl/tmds_encoder.v > "$scratch/rtl/tmds_encoder.v"
COLUMNS=4096 klt synthesize "$scratch/flow/encoder/request.json" --pdk ihp-sg13g2 \
    --format json > "$scratch/synthesis.json"
gates=$(jq -er '.netlist_path.path' "$scratch/synthesis.json")
sha256sum "$scratch/rtl/tmds_encoder.v" "$gates"

# Reject a stale netlist even before simulation.
status=0
klt synthesize flow/encoder/request.json --pdk ihp-sg13g2 \
    --check flow/encoder/synthesis.json --netlist "$gates" --format json \
    > "$scratch/drift.json" || status=$?
test "$status" = 3
jq -e '[.checks[] | select(.match == false) | .field] == ["netlist_sha256"]' "$scratch/drift.json"

# Compile each mutant directly. A build error cannot count as detection.
for design in rtl gates; do
    sources="../$scratch/rtl/tmds_encoder.v"
    if [[ $design == gates ]]; then
        sources="$cells/sg13g2_udp.v $cells/sg13g2_stdcell.v ../$gates"
    fi
    build="sim_build/d1-fault-$design"
    status=0
    make -s -C verification -B sim COCOTB_TOPLEVEL=tmds_encoder \
        COCOTB_TEST_MODULES=test_d1 VERILOG_SOURCES="$sources" \
        SIM_BUILD="$build" COCOTB_RESULTS_FILE="$build/results.xml" \
        > "$scratch/$design.txt" || status=$?
    echo "$design make exit $status"
    test "$status" != 0
    grep -F 'character 1, RD -8, byte 0x00: TMDS 0x100 != 0x3ff' "$scratch/$design.txt"
done
