# sg13g2-tmds-tx target specification

Status: proposed

Rationale, changes from the README draft, source revisions and open evidence are
in [`decision-records/DR-0001-target-spec.md`](decision-records/DR-0001-target-spec.md).
This file states requirements. It records no result: nothing is designed or
measured yet. Circuit topology is a design choice.

A DVI-mode transmitter only. Nothing here is HDMI-certified or HDMI-branded.

## 1. Signaling reference

| Term | Definition |
|---|---|
| Pixel clock `f_pix` | 74.25 MHz baseline (720p60), period `T_pix` = 13.468 ns. Range 25.000 MHz to 74.25 MHz (25.175 MHz VGA 60 Hz is inside it). |
| Data rate | `10 × f_pix` per data lane: 742.5 Mb/s baseline, 250 Mb/s at the bottom of the range. |
| Unit interval `UI` | One data bit, `1 / (10 × f_pix)`: 1.3468 ns at baseline, 4.000 ns at 25 MHz. Every "UI" limit refers to this, on the clock lane too. |
| Data lanes | Three. Channel 0 carries blue and (C0, C1) = (HSYNC, VSYNC); channel 1 green and (CTL0, CTL1); channel 2 red and (CTL2, CTL3). Bit 0 of each 10-bit character is sent first. |
| Forwarded clock | One lane at `f_pix`, not `10 × f_pix`: it repeats the character `1111100000` (written bit 9 to bit 0, so five low bits are sent, then five high), 50 % duty, one period per 10 UI. |
| Single-ended / differential | `V+`, `V−` are pad voltages. Differential `V_d = V+ − V−`; peak-to-peak differential is twice the single-ended swing. |
| Termination | 50 Ω from each pad to `AVCC`, at the far end. DC coupled. No on-die source termination is assumed or required. |

**Baseline** is 25–74.25 MHz pixel clock, and every "Target" below. **Stretch**
values (including 1080p60, 148.5 MHz, 1.485 Gb/s, UI 673 ps) are reported when
attempted and never gate acceptance.

## 2. Conditions

### 2.1 Process, supply, temperature

Process models come from IHP-Open-PDK 0.3.0 (section 4.1).

| Axis | Values |
|---|---|
| MOS process | `mos_tt`, `mos_ff`, `mos_ss`, `mos_sf`, `mos_fs` in `cornerMOSlv.lib` and `cornerMOShv.lib`, same label for both |
| Passive / other | Each on-die resistor, capacitor, diode or HBT in the simulated circuit uses its PDK corner sections. Resistors: `res_typ`, `res_bcs`, `res_wcs`, fully crossed with the MOS corners. |
| Junction temperature | −40, 27, 125 °C |
| `VDD1V2` | 1.08, 1.20, 1.32 V |
| `AVCC` | 3.135, 3.300, 3.465 V |

**G135** is the full factorial of the five MOS corners, three temperatures,
three `VDD1V2` and three `AVCC` values (135 points), times the resistor corners
when on-die resistors are present. **NOM** is `tt`, 27 °C, 1.20 V, 3.300 V.

Other fixed test conditions for analog checks: 50.0 Ω terminations; total
external capacitance `C_load` = 1.5 pF from each pad to ground (in addition to
on-die and extracted pad capacitance); stimulus is the real serializer and
pre-driver, driven by a PRBS of at least 2⁷−1 bits, not an ideal source at the
output device gates. Any external bias current or voltage the block needs is
declared with its tolerance and applied at both extremes. The input clocks are
declared with their duty-cycle range and applied at both extremes; input clock
jitter is zero (the PLL is outside this block).

### 2.2 Digital timing corners

`sg13g2_stdcell` Liberty: `slow_1p08V_125C`, `typ_1p20V_25C`,
`fast_1p32V_m40C`. Custom cells in a timed path are characterised or simulated
at the matching conditions.

### 2.3 Mismatch and statistical pass rule

Applies to the rows marked **S**. Run 300 Monte Carlo samples with local
mismatch (`*_mismatch` sections) at each of: NOM, and the two G135 points with
the smallest margin for that row (one against each bound of a two-sided row).
Seeds are recorded. A point passes only if **all 300 samples meet the limit**
and `|sample mean − limit| ≥ 3 × sample standard deviation` for each bound. A
sample that fails to converge is a failure. Zero failures in 300 bounds the
failure fraction below 1 % at 95 % confidence; no stronger yield claim is made.
Global process spread is covered by G135, not by Monte Carlo. The SOA checks of
section 4 are applied to every sample of these runs.

## 3. Requirement rows

A row passes only when every listed condition passes. "Sim" is ngspice via
`klt sim`; "bench" is cocotb + Icarus; "extracted" uses the netlist of section 6.

| ID | Row | Limit or expected behaviour | Conditions | Verification | Stretch |
|---|---|---|---|---|---|
| R1 | Supplies and temperature | All E, T, P and SOA rows hold over `VDD1V2` 1.2 V ± 10 %, `AVCC` 3.3 V ± 5 %, −40 to 125 °C | G135 | sim and STA per row | — |
| R2 | Data rate and forwarded clock | Data lanes at `10 × f_pix` for `f_pix` 25 to 74.25 MHz; clock lane at `f_pix` as in section 1, duty 45–55 % at the pads, fixed phase relative to character boundaries after reset (the phase is documented) | bench at 25, 25.175 and 74.25 MHz; duty: G135 at 25 and 74.25 MHz | bench bit-level capture; extracted sim for duty | 1.485 Gb/s, `f_pix` 148.5 MHz |
| E1 | Differential swing and levels (**S**) | Single-ended low `AVCC − 600 mV` to `AVCC − 400 mV`; single-ended high within `AVCC ± 10 mV`; differential 800 to 1200 mVpp. Levels are the settled values (median of the central 20 % of the bit) on every bit following a run of at least 2 equal bits; the worst bit counts | G135 at 74.25 and 25 MHz; section 2.3 | extracted sim | — |
| E2 | 20–80 % rise and fall time (**S**) | `75 ps ≤ t_r, t_f ≤ 0.40 UI` (538 ps at 742.5 Mb/s) on `V_d`, data and clock lanes; 20 % and 80 % of the settled levels of E1; every edge | `C_load` 1.5 pF; also the lower bound with `C_load` = 0. G135 at 74.25 and 25 MHz; section 2.3 | extracted sim | upper bound `0.30 UI` |
| E3 | Intra-pair skew (**S**) | `≤ 0.15 UI` and `≤ 200 ps` at 742.5 Mb/s (`≤ 0.15 UI` at lower rates): time between the 50 % crossings of `V+` and of `V−` for the same transition; worst edge | G135; section 2.3; extracted pair routing to the pads | extracted sim | `≤ 0.10 UI` |
| E4 | Inter-pair skew | `≤ 0.20 T_pix` (2.69 ns at baseline) between the 50 % differential crossings of the same character boundary on any two of the four lanes | G135 | extracted sim | — |
| D1 | Active-video coding and running disparity | Bit-exact with the DVI 1.0 TMDS encoder, against an independently written reference model: all 256 byte values from every reachable disparity state, and streams that drive disparity positive, negative and zero. Per-channel running disparity matches the model after every character | RTL and post-synthesis netlist | bench | — |
| D2 | Blanking control symbols | With data enable low, the 10-bit character (written bit 9 to bit 0) for (C1, C0) is 00 → `1101010100`, 01 → `0010101011`, 10 → `0101010100`, 11 → `1010101011`; disparity resets to 0; the first active character after blanking matches the model. Channel mapping of section 1 | all four tokens on all three channels; reset and restart | bench, through the serializer | — |
| D3 | Serialization | Every character appears on its lane LSB first, with no omitted, duplicated or slipped bit, with latency documented and equal on all lanes | bench at 25 and 74.25 MHz, including reset and restart | bench | — |
| T1 | Digital timing | Zero setup, hold, recovery, removal and minimum-pulse-width violations; every clock-domain or half-rate crossing has a stated constraint | section 2.2, at `f_pix` 74.25 MHz, post-route parasitics | `klt sta`; custom paths by extracted sim | meets 148.5 MHz |
| P1 | Active power | `P = P_VDD1V2 + P_AVCC ≤ 160 mW` (section 5) | NOM, 74.25 MHz, four lanes, PRBS on the data lanes | extracted sim plus activity-based digital power | `≤ 145 mW` |
| A1 | Macro area | `≤ 0.30 mm²` (section 6) | final GDS | `klt` layout measurement | `≤ 0.20 mm²` |
| V1 | DRC | zero violations (section 6) | final GDS | `klt drc` | — |
| V2 | LVS | match (section 6) | final GDS | `klt lvs` | — |
| S1–S6 | Output safe operating area | section 4 | section 4 | extracted sim | — |

## 4. Output safe operating area

### 4.1 References

IHP-Open-PDK release **v0.3.0**, variant `ihp-sg13g2`.

| Ref | Source | What it gives |
|---|---|---|
| [PS] | `libs.doc/doc/SG13G2_os_process_spec.pdf`, Rev. 1.2 (2023-12-20), sha256 `974d505886ee62932a50c52c22fbc290db4a70d8a7ce129c0ca8d7934aee160e` | §2.1–2.3: LV `V_GS ≤ 1.65 V` at 125 °C. §2.4, 2.6: HV NMOS `V_GS ≤ 3.3 V` (maximum) at 27 °C for `L_G ≥ 0.6 µm`. §2.4 `BVDSS` min 5.3 V, typ 6.1 V; §2.1 LV `BVDSS` min 2.0 V; junction breakdown 12 V typ. §2.15 current densities (11 years at 105 °C) |
| [MC] | `libs.tech/ngspice/models/sg13g2_moshv_parm.lib` (sha256 `eea5bbed39184cb1e2654ae29425a9ed6ee2f2341d6cb76c472591c75237bd35`) and `sg13g2_moslv_parm.lib` (sha256 `cbf10b8453a18bb70b8ad0d6e40faa0937338e699b5460947a94900db6c92a6e`) | Simulator SOA-check values, off by default (`SWSOA = 0`). HV: `VGS/VGD/VGB/VDS_MAX` 3.0 V, `VDB/VSB_MAX` 1.6 V. LV: all 1.6 V |

**Operating limits and breakdown ratings are different things.** `BVDSS` and
junction breakdown are leakage-threshold test values. They are **never** used as
operating limits here, so the 5.3 V HV `BVDSS` does not license 3.465 V across
any oxide.

The two PDK sources disagree and neither publishes time-dependent data. The
limits below are this project's operating limits, proposed for EE decision.

### 4.2 Limits (instantaneous, absolute value, every device connected directly or through a channel or resistor to a TX pad, and every pre-driver device)

| ID | Quantity | Limit |
|---|---|---|
| S1 | HV MOS `V_GS`, `V_GD`, `V_GB`, `V_DS`, with drawn `L ≥ 0.6 µm` | `≤ 3.3 V` [PS] |
| S2 | The same, HV MOS with `L < 0.6 µm` | `≤ 3.0 V` [MC]; [PS] states no 3.3 V limit for these |
| S3 | LV MOS `V_GS`, `V_GD`, `V_GB`, `V_DS` | `≤ 1.65 V` [PS] |
| S4 | Source/drain-to-bulk junctions | reverse `≤ 3.465 V` for HV, `≤ 1.65 V` for LV; forward `≤ 0.3 V` |
| S5 | Current: every wire, contact, via and resistor on an output path | average current `≤` the [PS] §2.15 value (resistors: §2.8, §2.9); every junction forward current `≤ 1 µA` |
| S6 | Back-power and off-state (core unpowered, `AVCC` present) | each pad sinks `≤ 200 µA` in DC; `VDD1V2`, left floating with 100 kΩ to ground, stays `≤ 0.12 V` |

No time-at-overshoot allowance applies, because the PDK publishes none. Any
other device type on a pad (HBT, MIM, ESD diode, taped-out IO cell) needs its
own limits added through a decision record, with a citation, before use.

Every run also reports, with `SWSOA = 1` or equivalent probing, each excursion
beyond an [MC] value that is within S1–S4. These do not fail a row; each needs a
written disposition at signoff.

### 4.3 Scenarios

`AVCC` max means 3.465 V. "Ramp" rates are applied at each listed value. Hot
plug includes 5 nH in series with each pad and with the `AVCC` source, and is
also run with 0 nH.

| Case | `VDD1V2` | Sink | Stimulus |
|---|---|---|---|
| N | 1.08–1.32 V | connected, `AVCC` 3.135–3.465 V | normal switching at 25 and 74.25 MHz; reset asserted; clock stopped with data static at 0 and at 1 |
| O | on | pads open (no sink) | switching and static |
| H1 | on | plug and unplug | `AVCC` 0 ↔ max, edge 1 ns, 1 µs, 1 ms; also one leg of a pair connected before the other |
| H2 | 0 V | plug and unplug | as H1 |
| H3 | ramps 0 ↔ 1.32 V in 1 µs, 100 µs, 10 ms | connected at max | both ramp directions, inputs and clocks unknown/toggling |
| H4 | 0 V, both as a 0 V source and floating (S6 load) | connected at max | static, run to a settled DC solution so floating internal nodes reach their leakage values |

N is graded over G135. O and H1–H4 are graded over the five MOS corners × three
temperatures at `AVCC` max (15 points), with resistor corners as in 2.1. All of
S1–S6 apply to every case, except that the S6 pad-current limit applies to H2,
H3 at `VDD1V2` = 0 and H4. The evidence lists, per device and terminal pair, the
peak value, the case and the point where it occurred.

## 5. Active power boundary

`P = P_VDD1V2 + P_AVCC`, each the time average over at least 127 characters:

- `P_VDD1V2`: `1.20 V ×` all current into the block's `VDD1V2` pins (encoders,
  serializers, clock distribution inside the block, pre-drivers, bias).
- `P_AVCC`: `3.30 V ×` all current drawn from the `AVCC` source: the four lanes'
  currents through the external terminations, plus any `AVCC` supply pin of the
  block (bias, cascode gate network).
- Excluded: PLL, pixel source, bandgap/reference generation outside the block
  (current it sources *into* the block is counted at 3.30 V), IO ring not part
  of the block.

At the nominal 10 mA per lane, `P_AVCC` output current alone is
`4 × 10 mA × 3.3 V = 132 mW`: 20 mW in the external terminations and 112 mW on
die. The 160 mW limit therefore leaves 28 mW for the core and bias; this is a
budget, not an estimate. Evidence reports `P_VDD1V2`, `P_AVCC`, the external
termination power and on-die power (`P` minus termination power) separately.

## 6. Physical verification and evidence

**Macro.** One top cell containing the three encoders, four serializers, four
output drivers, pre-drivers, block-local bias, decoupling and any ESD devices
the block adds on its pads. Bond pads and a surrounding pad ring are excluded.

- **Area (A1):** area of the rectangle bounding all drawn geometry of the top
  cell in the signed-off GDS. The evidence gives the GDS hash, the dimensions
  and the command.
- **DRC (V1):** `klt drc` with the SG13G2 deck of the pinned PDK on the full
  top cell: zero violations, including density rules applicable at macro level.
  A rule that cannot be run, or any waiver, is listed and needs a decision
  record; without one it is a failure.
- **LVS (V2):** `klt lvs` of the full top cell, digital and analog together,
  against the netlist that was simulated: match, with no black-boxed custom
  block.
- **Extraction:** from the same GDS hash, with wire and via **resistance and
  capacitance**, including coupling between `TX+` and `TX−` and to neighbours,
  from the pads back through the pre-driver and serializer. A capacitance-only
  or schematic netlist does not pass an "extracted" row. If the tool cannot
  produce this, the row stays open and the gap is filed against the tool.
- **Extracted skew and timing (E3, E4, T1):** section 3 limits on that netlist
  and on post-route parasitics; the evidence includes per-leg routed length,
  extracted R and C, and the measured skew.

A passing record names the commit, GDS and netlist hashes, PDK and tool
versions, commands, conditions, every point's result and raw report paths.
Records are append-only. A missing or non-converged point is not a pass.
