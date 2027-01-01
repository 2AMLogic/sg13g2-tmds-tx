# flow

Synthesis and place-and-route recipes (Yosys, OpenROAD), driven through klt.

## D1 encoder synthesis

The [request](encoder/request.json) maps the pinned encoder alone to
`sg13g2_stdcell` with the `typ_1p20V_25C` Liberty and a 13.468 ns clock
target. The [klt report](encoder/synthesis.json) records the hashes of the
inputs and [mapped netlist](encoder/tmds_encoder_synth.v). This logic
check leaves post-route timing to T1.

Use the [verification environment](../verification/README.md), `jq` and
`klt` with `synthesize --check --netlist`. Regeneration also needs Yosys
and its bundled ABC. The recorded tools were Yosys 0.67+post
(`b8e7da6f40ae8f552c116bf6c359b07c6533e159`) and the klt revision below.
From the repository root, set `PDK_ROOT` to the parent of `ihp-sg13g2`.
For a fresh install use the same IHP-Open-PDK v0.3.0 release as the
[analog harness](../sim/README.md).

```sh
set -eu
python -m pip install 'git+https://github.com/2AMLogic/klayout-tools@978f7464fae1eb23946929da55afd088736602ae'
export PDK_ROOT="$PWD/flow/build/IHP-Open-PDK"
git clone --depth 1 --branch v0.3.0 --filter=blob:none --sparse \
    https://github.com/IHP-GmbH/IHP-Open-PDK "$PDK_ROOT"
git -C "$PDK_ROOT" sparse-checkout set ihp-sg13g2/libs.ref/sg13g2_stdcell/lib \
    ihp-sg13g2/libs.ref/sg13g2_stdcell/verilog ihp-sg13g2/libs.tech/ngspice/models
revision=$(git -C "$PDK_ROOT" rev-parse HEAD)
test "$revision" = "$(jq -r .pdk_version sim/toolchain.json)"
printf '%s\n' "$revision" > "$PDK_ROOT/ihp-sg13g2/SOURCES"
```

To regenerate and compare without overwriting evidence, run the following
from the repository root. The report names the generated Verilog inside
`flow/encoder/.klt/`. The byte comparison includes the Yosys build header.

```sh
set -eu
mkdir -p flow/build
COLUMNS=4096 klt synthesize flow/encoder/request.json --pdk ihp-sg13g2 \
    --format json > flow/build/synthesis.json
netlist=$(jq -er '.netlist_path.path' flow/build/synthesis.json)
cmp flow/encoder/tmds_encoder_synth.v "$netlist"
make -C verification d1
```

The [D1 check](../verification/README.md#d1-active-video) also runs
independently of regeneration. It checks the source, Liberty and mapped
bytes against the saved synthesis report and verifies the cell models
before simulating the snapshot. A changed mapping needs a new report,
simulation and evidence record before signoff.

## Structural power delivery (T1 item 11)

**Every `klt place-and-route` request in this directory carries a `power`
block, and every digital claim built on one is gated on three reads, not
one.** Without `request.power`, `klt place-and-route` still reaches
`target_stage: "route"` and reports `status: "ok"` having run no `tapcell`,
no `global_connect`, no `pdngen` and no filler placement — the routed DEF
has no `SPECIALNETS` section at all, and gate-level LVS still reports
`match`, because a signal-only compare has nothing to say about power. That
is the exact shape `sky130-fpga#41` and `sky130-usb2-phy#59` shipped with.

**`power.row_rail.emitted: true` in a response is not evidence of a PDN
either.** It is a `sky130_fd_sc_hd`-only routing-obstruction fallback
(klayout-tools issue #1442): a real, drawn row-rail shape that keeps the
router from treating a standard cell's own `VPWR`/`VGND` rail as open space
even when `request.power` was omitted entirely. It draws no strap grid, runs
no `tapcell`, and inserts no filler — `emitted: true` only means the
fallback fired, never that a PDN exists.

The three gates, and where each is read:

1. **`power.pdn: true`** in the P&R response, with a named tapcell master.
2. **`power_connectivity.status: "match"`** in a `klt lvs` response — which
   requires `reference.form: "gate-level-verilog"`, the only reference form
   for which `klt lvs` runs the power/ground half of the compare at all.
   Gate on **both** `status` and `power_connectivity.status`; the exit code
   reflects the signal verdict only.
3. **A `klt erc` supply read** declaring `power_net`/`ground_net` as
   `"kind": "supply"` over every strap layer, reporting one electrical
   island per supply and zero `missing_tie`.

No `request-par.json` is scaffolded here, so gate 1 above stays out of
reach until one is: the generator that scaffolded this repo has no PDN strap
geometry for this PDK — no verified tap and endcap masters or strap layers to
put in a `power` block. That is a gap in the generator's coverage, not a
statement about this PDK's standard-cell library, which the generator has not
characterized. To enable gate 1, establish which tap and
endcap masters and strap layers this PDK's flow uses, and write the
`power` block from what you establish — or add that geometry to the
generator's `pnr_power_*` tables and regenerate.
