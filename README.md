# sg13g2-tmds-tx

A DVI-mode TMDS transmitter on the [IHP SG13G2](https://github.com/IHP-GmbH/IHP-Open-PDK) open PDK,
designed by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the open-source
flow — cocotb + Icarus and Yosys/OpenROAD on the digital side, xschem + ngspice
on the analog side.

It encodes 24-bit RGB pixel data and blanking sync controls into three 8b/10b DC-balanced TMDS data lanes plus a differential pixel-rate clock lane, serialized 10:1 in the 1.2 V digital domain and driven onto four 50-ohm-terminated 3.3 V differential current-mode output pairs. At 720p60 the data lanes run at 742.5 Mb/s and the clock lane at 74.25 MHz.

## Status

```
Area (measured, post-layout): not yet measured
Design stage: spec
```

<!-- The two fields above are correct as they stand for a repo where nothing is
     built yet, so there is nothing to fill in here — only to keep current. They
     are a fixed-location summary a chip-level integrator reads without parsing
     the prose below, so the keys, their spelling, and their order do not change.

     Area (measured, post-layout): the as-built area of a DRC-clean,
     LVS-matched layout, as a number with units (e.g. 1.059 mm²), taken from
     this repo's own committed measurement. Never a target, a plan, or an
     estimate — the target is row A1 of spec/target-spec.md.
     Until a layout exists, the literal "not yet measured".

     Design stage: exactly one token, from this ladder, in order —
     spec | schematic-sim | layout-DRC-LVS-clean | extracted-verified | silicon
     — describing what this repo has produced and recorded evidence for, never
     what it is aiming at. One token; not a range, not a hedge, not prose. -->

The pinned GF180 channel RTL runs in cocotb with Icarus at the 720p60
cadence. An ngspice fixture exercises SG13G2 HV switching with external
50 Ω terminations. The four-lane schematic models the final serializer
stage, pre-driver, open-drain output stage and bias. With terminations,
these blocks drew [135.835 mW at NOM](sim/tx-drv/records/20270101-151224-0c5c44d.md).
[Zero-load checks at both clock duties](sim/tx-drv/records/20270101-180441-1cea7c1.md)
at one ff point gave margins of 5.37 ps at 25 MHz and 4.55 ps at
74.25 MHz above the proposed 75 ps minimum with a 4 ps solver step.
At 2 ps the 74.25 MHz margin was 4.41 ps. Both 25 MHz runs at that step
failed to converge and remain ungraded.
The [G135 rerun](sim/tx-drv/README.md#resume-the-corrected-g135-sweep)
has [verified 999 of 2,160 units](sim/tx-drv/records/20270101-162826-fb87095.md), none with a
missed or marginal bound. Only the 25 MHz zero-load set is complete. The
other limiting corners and grid power are provisional. Mismatch,
safe-operating-area cases, layout and physical timing verification are
pending. The schematic results ratify no spec row.
[Digital regression](verification/README.md)
· [HV transient and corner selftest](sim/README.md)
· [Output path schematic](design/README.md)
· [Output path bench and records](sim/tx-drv/README.md)

**Not being built yet, and what it waits on:**

- **3.3 V sink termination and driver stress.** The maximum G135 AVCC
  setting is 3.465 V. A switching pad reached 3.46723 V in a local 5 ps
  check. Pad stress with the core unpowered still needs testing. S4 remains open
  for any HV junction with reverse bias above 1.6 V until a decision record
  cites a qualified limit. [Terminal limits and hot-plug cases](spec/target-spec.md#4-output-safe-operating-area)
- **Bit-clock generation.** Pairs with [`sg13g2-pll`](https://github.com/2AMLogic/sg13g2-pll) (371.25 MHz DDR / 742.5 MHz bit clock from 74.25 MHz pixel clock) and [`sg13g2-bandgap`](https://github.com/2AMLogic/sg13g2-bandgap) tail-current bias.
- **Matched 4-lane layout.** Waits for post-extraction eye-opening and intra-pair skew signoff.

## Built agent-native

Every specification, decision record, testbench, and line of documentation in
this repo is produced by AI agents working from a spec under ratification and an
append-only evidence trail — not human-authored work that agents merely
assisted with. Verification is the product: every claim traces to a recorded
result. Where the agents hit friction with the open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction gets
filed as a public issue against the tool itself, so the fix benefits everyone
using IHP SG13G2, not just this repo.

## Target specification

The [target specification](spec/target-spec.md) governs the limits, operating
conditions and pass rules for all four lanes. It is **partially ratified**.
Section 0 lists the ratified methods and one ratified requirement,
**D1** (active-video coding and running disparity).
[DR-0002](spec/decision-records/DR-0002-d1.md) cites the
[exhaustive check](verification/records/20270101-51ca88e.md) of all
2,304 disparity and byte pairs on the pinned RTL and its SG13G2 netlist.

The other 20 numbered rows remain **proposed**, including P1's target of
160 mW delivered by both supplies at the nominal corner (NOM).
[#3](https://github.com/2AMLogic/sg13g2-tmds-tx/issues/3) covers schematic
driver characterization against the proposed targets. Rows requiring
extraction need measurements from the layout netlist specified in §6.
Full acceptance requires evidence on the same design revision.

The [historical README draft](https://github.com/2AMLogic/sg13g2-tmds-tx/blob/53ecda411522404d7b5de78491e39bf0b6e9aa81/README.md#target-specification-draft--engineering-to-ratify-see-issue-1)
gave a 110 mW power target. [DR-0001](spec/decision-records/DR-0001-target-spec.md)
explains the change and lists the evidence outstanding for implementation signoff.

## Repo layout

```
design/        schematics (xschem)
flow/          synthesis + place-and-route (Yosys, OpenROAD)
layout/        physical verification (DRC/LVS) + its tooling; artifact locations set by the adopted flow
measurements/  silicon characterization (empty until tape-out)
rtl/           Verilog sources
sim/           analog testbenches + PVT corner results
spec/          target spec + decision records
verification/  cocotb testbenches
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).
