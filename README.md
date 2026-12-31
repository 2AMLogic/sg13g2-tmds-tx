# sg13g2-tmds-tx

A DVI-mode TMDS transmitter on the [IHP SG13G2](https://github.com/IHP-GmbH/IHP-Open-PDK) open PDK,
designed by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the open-source
flow — cocotb + Icarus and Yosys/OpenROAD on the digital side, xschem + ngspice
on the analog side.

It encodes 24-bit RGB pixel data and blanking sync controls into three 8b/10b DC-balanced TMDS data lanes plus a differential pixel-rate clock lane, serialized 10:1 in the 1.2 V digital domain and driven onto four 50-ohm-terminated 3.3 V differential current-mode output pairs up to 742.5 Mb/s/lane (720p60).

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
     estimate — the ratified bound is the AREA row of the target-specification
     table below. Until a layout exists, the literal "not yet measured".

     Design stage: exactly one token, from this ladder, in order —
     spec | schematic-sim | layout-DRC-LVS-clean | extracted-verified | silicon
     — describing what this repo has produced and recorded evidence for, never
     what it is aiming at. One token; not a range, not a hedge, not prose. -->

The pinned GF180 channel RTL runs in cocotb with Icarus at the 720p60
cadence. An ngspice fixture exercises SG13G2 HV switching with external
50 Ω terminations. The transistor-level driver design, layout and physical
timing verification are pending. [Digital regression](verification/README.md)
· [HV transient and corner selftest](sim/README.md)

**Not being built yet, and what it waits on:**

- **3.3 V sink termination and `sg13_hv` open-drain driver SOA.** A standard DVI/TMDS receiver terminates `TX+`/`TX-` through 50 Ω to `AVCC = 3.3 V ± 5 %` (`3.465 V` max). While `sg13_hv_nmos` drain breakdown is ≥ 5.3 V, its gate is rated to 3.3 V (`1.65 V` for `sg13_lv`), so the 1.2 V → driver pre-driver swing and cascode/open-drain topology must be verified across hot-plug, power-down, and 742.5 Mb/s switching (issue #1).
- **Bit-clock generation.** Pairs with [`sg13g2-pll`](https://github.com/2AMLogic/sg13g2-pll) (371.25 MHz DDR / 742.5 MHz bit clock from 74.25 MHz pixel clock) and [`sg13g2-bandgap`](https://github.com/2AMLogic/sg13g2-bandgap) tail-current bias.
- **Matched 4-lane layout.** Waits for post-extraction eye-opening and intra-pair skew signoff.

## Built agent-native

Every specification, decision record, testbench, and line of documentation in
this repo is produced by AI agents working from a ratified spec and an
append-only evidence trail — not human-authored work that agents merely
assisted with. Verification is the product: every claim traces to a recorded
result. Where the agents hit friction with the open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction gets
filed as a public issue against the tool itself, so the fix benefits everyone
using IHP SG13G2, not just this repo.

## Target specification (DRAFT — engineering to ratify, see issue #1)

| Parameter | Target | Stretch |
|---|---|---|
| Supplies (`VDD1V2` core / `AVCC` sink termination) | `VDD1V2`: 1.2 V ± 10 % (`sg13_lv` / `sg13g2_stdcell`); external sink termination `AVCC`: 3.3 V ± 5 % (−40 °C to 125 °C) | — |
| Lane serial data rate (3 data + 1 clock lane) | 250 Mb/s to 742.5 Mb/s per lane (VGA 60 Hz `25.175 MHz` through 720p60 `74.25 MHz` pixel clock) | 1.485 Gb/s (1080p60, leveraging SG13G2 device `f_T`) |
| Differential output swing (`V_swing,diff` into 50 Ω to `AVCC`) | 800 mVpp to 1200 mVpp (`400–600 mV` single-ended drop below `AVCC`, `I_tail ≈ 10 mA` per lane) across PVT | — |
| 20 %–80 % differential rise/fall time (`C_load ≤ 1.5 pF`) | `75 ps ≤ t_r, t_f ≤ 0.40 UI` (`≤ 538 ps` at 742.5 Mb/s) | `≤ 0.30 UI` |
| Intra-pair differential skew | `≤ 0.15 UI` (`≤ 200 ps` at 742.5 Mb/s) including extracted differential routing | `≤ 0.10 UI` |
| 8b/10b running-disparity & control coding | Bit-exact DVI 1.0 TMDS encoding across active video and blanking control tokens | — |
| Total active power (4 lanes at 742.5 Mb/s, `tt`, 27 °C) | ≤ 110 mW (including four 10 mA open-drain tail currents) | ≤ 80 mW |
| Macro area (encoder + 4× serializer + 4× CML driver) | ≤ 0.30 mm² | ≤ 0.20 mm² |

The proposed specification is [`spec/target-spec.md`](spec/target-spec.md). It
differs from this draft table, notably on the power bound (see
[DR-0001](spec/decision-records/DR-0001-target-spec.md)), and is not ratified.

Issue #1 takes this target spec through review. A separate EE reviewer and a
separate market reviewer, neither the author of the PR or of the design, read
centrally pinned instructions and record their reviews against the PR's current
head. The PR can merge once both reviews approve that head and the usual
Loom merge requirements are met. The operator has a 24-hour post-merge veto.
A new push to the PR restarts both reviews.

## Repo layout

```
design/        schematics (xschem)
flow/          synthesis + place-and-route (Yosys, OpenROAD)
layout/        physical verification (DRC/LVS) + its tooling; artifact locations set by the adopted flow
measurements/  silicon characterization (empty until tape-out)
rtl/           Verilog sources
sim/           analog testbenches + PVT corner results
spec/          ratified spec + decision records
verification/  cocotb testbenches
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).
