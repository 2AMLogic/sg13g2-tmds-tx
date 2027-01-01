# SG13G2 HV pair transient

Two open-drain `sg13_hv_nmos` devices steer an ideal 10 mA tail current.
Each drain has 1 pF to ground and a 50 Ω termination to the external AVCC
supply. Complementary 1.2–2.4 V gate pulses change every 1.3468 ns (742.5 Mb/s) with
40 ps edges. The bench samples TX+ minus TX− at four bit centers and
measures the intervals between three consecutive differential zero
crossings. The common-source voltage shows process variation even when the
tail source holds the settled differential swing nearly constant.
[Netlist](hv-pair/testbench/pair.spice) · [Measurements and limits](hv-pair/testbench/tb.json)

## Prepare the models

Use ngspice 47 or newer with OSDI support and Python 3.10+. The recorded
Linux x86-64 build used OpenVAF-Reloaded v24.0.1mob. Its release archive
has SHA-256 `3297e32f68becf5e0d4709d7f731d7d26f87f88dc136041334677d3ab36279e3`.
The executable needs libLLVM.so.21.1 on Linux. The SG13G2 SerDes build
reference includes the pinned Ubuntu 24.04 library package and extraction
commands. [Compiler release](https://github.com/OpenVAF/OpenVAF-Reloaded/releases/tag/v24.0.1mob)
· [Linux build reference](https://github.com/2AMLogic/sg13g2-serdes/blob/8079f4ad17da724b15b98450ce8065bcb91b08df/sim/tools/build-osdi.sh)

From this repository's root, with `openvaf-r` on PATH, build from a fresh
checkout. The emitted SOURCES marker comes from the checked-out Git commit.
[PDK release](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/v0.3.0) · [Pin](toolchain.json)

```sh
set -eu
pdk_checkout="$(mktemp -d)/IHP-Open-PDK"
git clone --depth 1 --branch v0.3.0 --filter=blob:none --sparse \
    https://github.com/IHP-GmbH/IHP-Open-PDK "$pdk_checkout"
git -C "$pdk_checkout" sparse-checkout set ihp-sg13g2/libs.tech/ngspice \
    ihp-sg13g2/libs.tech/verilog-a/psp103
revision=$(git -C "$pdk_checkout" rev-parse HEAD)
test "$revision" = "$(python3 -c 'import json; print(json.load(open("sim/toolchain.json"))["pdk_version"])')"
export IHP_PDK_PATH="$pdk_checkout/ihp-sg13g2"
tech_dir="$IHP_PDK_PATH/libs.tech"
mkdir -p "$tech_dir/ngspice/osdi"
(
    cd "$tech_dir/verilog-a/psp103"
    for model in psp103 psp103_nqs; do
        openvaf-r -D__NGSPICE__ -o "$tech_dir/ngspice/osdi/$model.osdi" "$model.va"
    done
)
printf '%s\n' "$revision" > "$IHP_PDK_PATH/SOURCES"
```

For an existing installation, export `IHP_PDK_PATH` to the identified
variant directory, or set `PDK_ROOT` to its parent and `PDK=ihp-sg13g2`.
Each command checks the revision and runs a DC operating point with one HV
NMOS in each of the card's QS and NQS modes. It requires nonzero drain
current from both. The probe and transients use `ngspice -n -b`, a
harness-owned system startup file (`SPICE_SCRIPTS`) that loads nothing, and
explicit `pre_osdi` paths in their decks, so host-preloaded models cannot
stand in for the selected PDK's.

## Reproduce

```sh
python3 -m unittest -v verification.test_hv_preflight
python3 -m sim.harness.cli run sim/hv-pair --nominal \
    --subset-reason 'Record the tt, 27 C, 3.3 V switching waveform measurements'
python3 -m sim.harness.cli run sim/hv-pair --no-write
python3 -m sim.harness.cli selftest sim/hv-pair
```

The nominal run retains the composed deck, frozen inputs, simulator log
and Markdown record. Use `--no-write` for a disposable run. The full grid
uses tt/ff/ss/fs/sf, −40/27/125 °C and 3.135/3.300/3.465 V. The selftest
repeats all 45 points with every process label selecting `mos_tt`, then
compares measurements at fixed temperature and supply. Both grids' logs
are retained under the printed scratch directory. The preflight regression
uses temporary variant directories to exercise missing and mismatched
identity, a missing library, and a loadable library of the wrong device type,
including with a host `spinit` that preloads working libraries. It also checks
that configuration and usage errors are reported before any model probe.

[Recorded switching samples, full selftest grid and preflight outcomes](../verification/records/20261230-e157f67.md)

## TX output path bench

The four-lane output path schematic in `design/` has its own bench: G135 at two
pixel rates, two loads, and both extremes of bias and clock duty, run as
`klt sim` deck lists on the batch fleet. It defines its own two-supply grid.
Local runs share the harness's [empty ngspice system startup file](harness/ngspice-scripts/spinit).
[Bench, grading rules and records](tx-drv/README.md)
