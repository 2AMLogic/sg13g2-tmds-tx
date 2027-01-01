# sg13g2-tmds-tx target specification

Status: PARTIALLY RATIFIED — per part, in section 0

Rationale, changes from the README draft, source revisions and open evidence are
in [`decision-records/DR-0001-target-spec.md`](decision-records/DR-0001-target-spec.md).
This file states requirements. It records no result and marks no row as met.
Circuit topology is a design choice.

A DVI-mode transmitter only. Nothing here is HDMI-certified or HDMI-branded.

## 0. Ratification status

Ratification is per part of this file, not per file. The EE key's review of head
`5ef4663` graded every requirement row of section 3 and every limit row of
section 4.2 `insufficient-evidence`: no pad driver, pre-driver or layout exists,
so the extracted benches, mismatch runs, timing, power, area and DRC/LVS reports
that would justify each number cannot be run yet. This record therefore ratifies
only the parts that stand without them and leaves each numbered row **proposed**.

| Part | Status |
|---|---|
| §1 Signaling reference, §2 Conditions, §4.1 References, §4.3 Scenarios, §5 Active power boundary, §6 Physical verification and evidence | **RATIFIED**: the definitions, corner grid, statistical rule, scenario set, power boundary and evidence tier |
| §3 rows R1, R2, E1, E2, E3, E4, E5, D1, D2, D3, T1, P1, A1, V1, V2 | **proposed** |
| §4.2 rows S1, S2, S3, S4, S5, S6 | **proposed** |

A proposed row binds design work as a target and is quoted as a target, never as
a ratified limit, and never as a compliance claim. It is ratified by a later
decision record that records the section 6 evidence for that row on one design
revision; that record may move the number. A proposed row may not be relaxed to
make a result pass, exactly as a ratified one may not — the difference is what
the project has committed to, not how freely the number may move.

Sections 1 and 2 define **test conditions**. Their rate range, supplies and
temperatures are what a bench applies, not ratings the block has achieved; R1
and R2 carry the same numbers as requirements and are proposed. The grading
rules written under the section 4.2 table belong to rows S1–S6 and are proposed
with them.

Work that produces row evidence, starting with driver characterization
([#3](https://github.com/2AMLogic/sg13g2-tmds-tx/issues/3)), uses the ratified
methods as they stand and compares its results with the section 3 and 4.2
numbers as proposed targets. It does not wait for those rows to be ratified,
because its results are part of what ratifies them.

Nothing is waived by this split: the open items of DR-0001 stay open, and
sections 1, 2 and 4 to 6 apply in full to every proposed row's eventual
evidence.

Every row ID in sections 3 and 4.2 appears on exactly one line of the table
above with the status `**proposed**`. `verification/test_spec_status.py` fails if
a row is missing, repeated, or has an empty or different status, so a row added
later cannot inherit a ratified status by being left out.

## 1. Signaling reference

| Term | Definition |
|---|---|
| Pixel clock `f_pix` | 74.25 MHz baseline (720p60), period `T_pix` = 13.468 ns. Range 25.000 MHz to 74.25 MHz (25.175 MHz VGA 60 Hz is inside it). |
| Data rate | `10 × f_pix` per data lane: 742.5 Mb/s baseline, 250 Mb/s at the bottom of the range. |
| Unit interval `UI` | One data bit, `1 / (10 × f_pix)`: 1.3468 ns at baseline, 4.000 ns at 25 MHz. Every "UI" limit refers to this, on the clock lane too. |
| Data lanes | Three. Channel 0 carries blue and (C0, C1) = (HSYNC, VSYNC); channel 1 green and (CTL0, CTL1); channel 2 red and (CTL2, CTL3). Bit 0 of each 10-bit character is sent first. |
| Forwarded clock | One lane at `f_pix`, not `10 × f_pix`: it repeats the forwarded-clock character below, 50 % duty, one period per 10 UI. |
| Forwarded-clock character | The 10-bit character `1111100000` (written bit 9 to bit 0, so five low bits are sent, then five high): 5 UI at each level. It is the forwarded clock's own pattern. Driven into a data lane's serializer input it is a **project stimulus** (E4, E5) for lane-to-lane alignment, not a DVI reference sequence, and it does not settle a level for as long as the level-reference sequence does. DVI 1.0 calls the *alternating* all-ones/all-zeros data stimulus its “half clock” pattern (§§4.7.1, 4.7.4), so this specification never uses “half-clock” for this five-low/five-high waveform. |
| Level-reference sequence | The DVI reference stimulus for settled levels: alternating all-ones (`1111111111`) and all-zeros (`0000000000`) characters at the serializer's 10-bit input, giving 10 UI at each level (DVI 1.0 §§4.7.1, 4.7.4, which names it the “half clock” pattern). Used by E2 measurement (a) on the three data lanes; the forwarded clock keeps its own pattern meanwhile. Both characters **are** in the encoder's output code set: with `de` high after reset the pixel-byte vector `00 00 FE 00 FE …` (repeating `00`/`FE` after the doubled first byte) emits `100 3FF 000 3FF 000 …` on `tmds`, so the sequence can be driven end to end through the pixel interface. Injecting the two characters directly at the serializer's 10-bit input is a bench choice, not a necessity. |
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
on-die and extracted pad capacitance) unless a row also names another value, as
E2 does for its lower bound; stimulus is the real serializer and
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

Applies to the rows marked **S**. Selection is **per bound, not per row**. A
bound is one limit on one observable in one declared test condition (graded
rate, `C_load`, measurement), because the limiting corner can differ between any
two of them:

| Row | Limits | Declared conditions | Bounds |
|---|---|---|---|
| E1 | single-ended low, single-ended high and differential swing, each two-sided: 6 | 74.25 and 25 MHz | 12 |
| E2 | `t_r` and `t_f`, each in measurements (a) and (b), each with `≤ 0.40 UI` at `C_load` 1.5 pF, `≥ 75 ps` at 1.5 pF and `≥ 75 ps` at 0: 12 | 74.25 and 25 MHz | 24 |
| E3 | `≤ 0.15 UI` at both rates; `≤ 200 ps` at 74.25 MHz only | as listed | 3 |

1. **Select.** For each bound, in that bound's own condition and over all lanes
   it applies to, take NOM and the G135 point with the smallest margin. The
   margin search includes both extremes of every external bias and input-clock
   duty cycle that §2.1 requires, and the run uses the worst one.
2. **Keep at least two corners per row.** If a row's bounds select fewer than two
   distinct G135 points other than NOM, add the point with the next smallest
   margin to each of its bounds, and repeat until there are at least two.
3. **Deduplicate.** Selections with the same G135 point, bias and duty extremes,
   rate, `C_load` and stimulus are run once. The evidence records which bounds
   each run was selected for, so one run is not counted as independent coverage
   of two bounds.
4. **Run** 300 Monte Carlo samples with local mismatch (`*_mismatch` sections)
   for each remaining selection, with seeds recorded.

A run passes only if, for every bound graded in its condition, **all 300 samples
meet the limit** and `|sample mean − limit| ≥ 3 × sample standard deviation`. A
sample that fails to converge is a failure. Zero failures in 300 independent
draws bounds the failure fraction below 0.994 % at 95 % confidence (one-sided)
**at that sampled point only**, for the bound that point was selected for; the
bound does not aggregate across points, rows or bounds, and no stronger yield
claim is made. No `target_yield` is declared, so `klt yield` reports these runs
without grading a yield claim (DR-0001 correction 20).

Global process spread is covered by G135, not by Monte Carlo. The SOA checks of
section 4 are applied to every sample of these runs.

## 3. Requirement rows

Every row in this section is **proposed** (section 0).

A row passes only when every listed condition passes. "Sim" is ngspice via
`klt sim`; "bench" is cocotb + Icarus; "extracted" uses the netlist of section 6.

| ID | Row | Limit or expected behaviour | Conditions | Verification | Stretch |
|---|---|---|---|---|---|
| R1 | Supplies and temperature | `VDD1V2` 1.2 V ± 10 %, `AVCC` 3.3 V ± 5 %, −40 to 125 °C; each row binds at the corners of §3.1 | §3.1 | sim and STA per row | — |
| R2 | Data rate and forwarded clock | Data lanes at `10 × f_pix` for `f_pix` 25 to 74.25 MHz; clock lane at `f_pix` as in section 1, duty 45–55 % at the pads, fixed phase relative to character boundaries after reset (the phase is documented) | bench at 25, 25.175 and 74.25 MHz; duty: G135 at 25 and 74.25 MHz | bench bit-level capture; extracted sim for duty | 1.485 Gb/s, `f_pix` 148.5 MHz |
| E1 | Differential swing and levels (**S**) | Single-ended low `AVCC − 600 mV` to `AVCC − 400 mV`; single-ended high within `AVCC ± 10 mV`; differential 800 to 1200 mVpp. Levels are the settled values (median of the central 20 % of the bit) on every bit following a run of at least 2 equal bits; the worst bit counts | G135 at 74.25 and 25 MHz; section 2.3 | extracted sim | — |
| E2 | 20–80 % rise and fall time (**S**) | `75 ps ≤ t_r, t_f ≤ 0.40 UI` (538 ps at 742.5 Mb/s) on `V_d`, data and clock lanes, in both measurements: (a) DVI reference: the level-reference sequence of section 1 on the three data lanes, with the forwarded clock as specified in section 1; each lane's 0 % and 100 % levels are the settled levels of **that lane's own** waveform — on a data lane the 10 UI plateaus of the level-reference sequence, on the clock lane the 5 UI plateaus of the forwarded-clock character — so no lane is graded against another lane's levels (DVI 1.0 §§4.7.1, 4.7.4); (b) worst edge: PRBS on the data lanes, 20 % and 80 % of the settled levels of E1, every edge | `C_load` 1.5 pF; also the lower bound with `C_load` = 0. G135 at 74.25 and 25 MHz; section 2.3 | extracted sim | upper bound `0.30 UI` |
| E3 | Intra-pair skew (**S**) | `≤ 0.15 UI` and `≤ 200 ps` at 742.5 Mb/s (`≤ 0.15 UI` at lower rates): time between the 50 % crossings of `V+` and of `V−` for the same transition; worst edge | G135 at 74.25 and 25 MHz — the 200 ps bound is graded at 74.25 MHz only, the `0.15 UI` bound at both; PRBS on the data lanes and the forwarded-clock character on the clock lane, as in E2 (b); section 2.3; extracted pair routing to the pads | extracted sim | `≤ 0.10 UI` |
| E4 | Inter-pair skew, data lanes | `≤ 0.20 T_pix` (2.69 ns at baseline), worst over every two data lanes, either leg (`V+` or `V−`) of each, and both edge directions: the difference between the times the two single-ended pad signals cross 50 % of their own settled swing for the same nominal transition | all three data lanes driven with the aligned forwarded-clock character of section 1 at the serializer's 10-bit input (a project stimulus, not the E2 level-reference sequence); probed at each of the six data pads; G135 at 74.25 and 25 MHz | extracted sim | — |
| E5 | Clock-to-data phase | for each clock leg and data leg, the measured offset between their 50 % crossings differs from the documented nominal phase (R2) by `≤ 0.20 T_pix`; both edge directions | the E4 stimulus (the aligned forwarded-clock character of section 1) with the clock lane running; G135 at 74.25 and 25 MHz | extracted sim | — |
| D1 | Active-video coding and running disparity | Bit-exact with the DVI 1.0 TMDS encoder, against an independently written reference model: all 256 byte values from every reachable disparity state, and streams that drive disparity positive, negative and zero. Per-channel running disparity matches the model after every character | RTL and post-synthesis netlist | bench | — |
| D2 | Blanking control symbols | With data enable low, the 10-bit character (written bit 9 to bit 0) for (C1, C0) is 00 → `1101010100`, 01 → `0010101011`, 10 → `0101010100`, 11 → `1010101011`; disparity resets to 0; the first active character after blanking matches the model. Channel mapping of section 1 | all four tokens on all three channels; reset and restart | bench, through the serializer | — |
| D3 | Serialization | Every character appears on its lane LSB first, with no omitted, duplicated or slipped bit, with latency documented and equal on all lanes | bench at 25 and 74.25 MHz, including reset and restart | bench | — |
| T1 | Digital timing | Zero setup, hold, recovery, removal and minimum-pulse-width violations; every clock-domain or half-rate crossing has a stated constraint | section 2.2, at `f_pix` 74.25 MHz, post-route parasitics | `klt sta`; custom paths by extracted sim | meets 148.5 MHz |
| P1 | Active power | `P = P_VDD1V2 + P_AVCC ≤ 160 mW` (section 5) | NOM, 74.25 MHz, four lanes, PRBS on the data lanes | extracted sim plus activity-based digital power | `≤ 145 mW` |
| A1 | Macro area | `≤ 0.30 mm²` (section 6) | final GDS | `klt` layout measurement | `≤ 0.20 mm²` |
| V1 | DRC | zero violations (section 6) | final GDS | `klt drc` | — |
| V2 | LVS | match (section 6) | final GDS | `klt lvs` | — |
| S1–S6 | Output safe operating area | section 4 | section 4 | extracted sim | — |

E1–E5 are **macro allocations**, referred to the pads with the §2.1 load. They
are not DVI compliance: DVI 1.0 grades a transmitter at TP2 (§4.3, Figure 4-6),
and passing separate level, edge and skew limits does not establish an eye
opening. The pad-to-connector network, the TP2 eye test and the TMDS clock
jitter budget belong to the integration record in
[issue #7](https://github.com/2AMLogic/sg13g2-tmds-tx/issues/7).

### 3.1 Where each row binds

Acceptance is one decision: every row passes at its corners below, on the same
design revision.

| Rows | Binding points |
|---|---|
| R2 duty, E1–E5 | G135 (rates as in the row), plus section 2.3 for **S** rows |
| R2 rate and phase, D1–D3 | logic simulation; no PVT |
| T1 | the three Liberty corners of §2.2 for `sg13g2_stdcell` paths. Every timing path through a transistor-level cell (at least any custom serializer stage, clock-lane generation, level shifter and pre-driver) is named in the evidence and swept by extracted sim over G135 |
| P1 | NOM only for the limit; G135 power is reported, not graded |
| S1–S6 | section 4.3 |
| A1, V1, V2 | the final GDS; no PVT |

## 4. Output safe operating area

### 4.1 References

IHP-Open-PDK release **v0.3.0**, variant `ihp-sg13g2`.

| Ref | Source | What it gives |
|---|---|---|
| [PS] | `libs.doc/doc/SG13G2_os_process_spec.pdf`, Rev. 1.2 (2023-12-20), sha256 `974d505886ee62932a50c52c22fbc290db4a70d8a7ce129c0ca8d7934aee160e` | §2.1–2.3: LV `V_GS ≤ 1.65 V` at 125 °C. §2.4, 2.6: HV NMOS `V_GS ≤ 3.3 V` (maximum) at 27 °C for `L_G ≥ 0.6 µm`. §2.5: the same for HV PMOS for `L_G ≥ 0.5 µm`. §2.4 `BVDSS` min 5.3 V, typ 6.1 V; §2.1 LV `BVDSS` min 2.0 V; junction breakdown 12 V typ. §2.15 current densities (11 years at 105 °C) |
| [MC] | `libs.tech/ngspice/models/sg13g2_moshv_parm.lib` (sha256 `eea5bbed39184cb1e2654ae29425a9ed6ee2f2341d6cb76c472591c75237bd35`) and `sg13g2_moslv_parm.lib` (sha256 `cbf10b8453a18bb70b8ad0d6e40faa0937338e699b5460947a94900db6c92a6e`) | Simulator SOA-check values, off by default (`SWSOA = 0`). HV: `VGS/VGD/VGB/VDS_MAX` 3.0 V, `VDB/VSB_MAX` 1.6 V. LV: all 1.6 V |

**Operating limits and breakdown ratings are different things.** `BVDSS` and
junction breakdown are leakage-threshold test values. They are **never** used as
operating limits here, so the 5.3 V HV `BVDSS` does not license 3.465 V across
any oxide.

The two PDK sources disagree and neither publishes time-dependent data. A [PS]
value is used only for the device, terminal pair and temperature it states.
Everywhere else the ceiling is the [MC] value, which is a simulator warning
level and not a reliability qualification. Where neither supports a needed
limit, the item is **open**: it cannot pass until a later decision record
supplies a cited qualification.

### 4.2 Limits

Every row in this section is **proposed** (section 0).

(absolute value, instantaneous unless the row says otherwise; every device connected directly or through a channel or resistor to a TX pad, and every pre-driver device)

| ID | Quantity | Limit |
|---|---|---|
| S1 | HV MOS `V_GS` only, at `T_j` = 27 °C: NMOS with drawn `L ≥ 0.6 µm`, PMOS with drawn `L ≥ 0.5 µm` | `≤ 3.3 V` [PS] |
| S2 | Every other HV MOS case: `V_GD`, `V_GB`, `V_DS` at any length and temperature; `V_GS` at −40 or 125 °C, or below the S1 lengths | `≤ 3.0 V` [MC] |
| S3 | LV MOS: `V_GS` at `T_j` = 125 °C; all other pairs and temperatures (`V_GD`, `V_GB`, `V_DS`, and `V_GS` at −40 and 27 °C) | `≤ 1.65 V` [PS] for the first; `≤ 1.6 V` [MC] for the rest |
| S4 | Source/drain-to-bulk junctions | LV reverse `≤ 1.6 V` [MC]. HV reverse: `≤ 1.6 V` [MC] passes; above 1.6 V is **open** (no qualified limit, see below). Forward `≤ 0.3 V`, LV and HV |
| S5 | Current: (i) every wire, contact, via and resistor on an output path; (ii) every source/drain-to-bulk junction | (i) **average** current, over the interval defined below, `≤` the [PS] §2.15 value (resistors: §2.8, §2.9) for the actual drawn width and contact/via count; (ii) forward conduction current `≤ 1 µA` at every instant |
| S6 | Back-power and off-state (core unpowered, `AVCC` present), **DC operating point only** (below) | each pad sinks `≤ 200 µA`; with the `VDD1V2` source disconnected and 100 kΩ from `VDD1V2` to ground, the rail stays `≤ 0.12 V` (at most 1.2 µA aggregate DC back-feed) |

No time-at-overshoot allowance applies, because the PDK publishes none. Any
other device type on a pad (HBT, MIM, ESD diode, taped-out IO cell) needs its
own limits added through a decision record, with a citation, before use.

**Instantaneous, averaged and DC limits.** S1–S4 and S5 (ii) hold at every
instant of every case, edges included. S5 (i) is an average and S6 is a DC
value; each is taken as follows.

**S5 (i) averaging interval.** The averaged quantity is the magnitude `|i(t)|`,
because the signed mean of a bidirectional current, such as a gate wire's, is
near zero at any width.

| Stimulus | Interval |
|---|---|
| Repeating switching (N, O, and H1 and H3 while the inputs toggle) | a whole number of stimulus periods, at least 127 characters, as in section 5 |
| Static (N with the clock stopped, O static, H4, and the held state after an edge) | none: the DC value |
| Plug, unplug or ramp edge (H1, H2, H3) | the largest average over any window as long as that edge or ramp (1 ns, 1 µs or 1 ms in H1 and H2; 1 µs, 100 µs or 10 ms in H3), searched from the start of the edge to the end of the run |

Every line that applies to a case is checked, and the largest result is graded.
The edge window is no longer than the event, so idle time around an edge cannot
dilute its current. The intervals are project rules: [PS] derives its values from
electromigration lifetime and states neither an averaging interval nor a pulse
rating, so a passing S5 makes no peak-current claim.

**S5 (ii) junction current.** This is the junction's conduction current. The
charging current of its depletion capacitance, which flows whenever the pad
moves, is not forward conduction. The S4 forward-voltage limit applies as well.

**S6 probe and DC state.** S6 grades leakage.

- *Probe.* The pad current is the current into the block's pad terminal, at the
  boundary of the macro of section 6, positive when the pad sinks current. The
  current of the external `C_load` is not part of it.
- *Value.* S6 is graded on a **converged DC operating point** with every source
  held at its value for the case, at the simulator's default `gmin` (1e-12 S) or
  lower. For H2 and H3 the solution starts from the final node voltages of that
  case's transient, so it is the state the edge leads to. A point that does not
  converge is not a pass. A transient value is never graded, however flat it is.
- *Why not a transient.* A small change over a window limits the slope, not the
  error that remains. A constant 1.3 µA into the 100 kΩ load with 100 pF on the
  rail moves by only 0.95 % from 24 to 25 µs and averages 118.8 mV there, inside
  the 0.12 V limit; its operating point is 130 mV, which fails.
- *Why not an edge.* At the 1 ns edge of case H2 the 1.5 pF load alone carries
  `1.5 pF × 3.465 V / 1 ns = 5.20 mA`, 26 × the 200 µA limit, with no leakage
  path involved. S1–S5 grade the edges.

**HV junctions (S4).** An NMOS on the p-substrate has its bulk at ground, so a
drain on a pad sees a reverse bias equal to the pad voltage: up to `AVCC`
3.465 V in normal high level and off-state, 1.865 V above the [MC] value, plus
any hot-plug overshoot. [PS] gives only a 12 V typical breakdown, which is not an
operating limit. The evidence lists, for every junction, its body connection
(substrate, or the net tying the well) and worst-case reverse bias with case and
point. S4, and therefore signoff, stays open for any HV junction above 1.6 V
until a decision record cites a qualified limit.

**Current lifetime (S5).** [PS] current densities are qualified for 11 years at
105 °C and give no derating. A passing S5 check claims that lifetime only for
`T_j ≤ 105 °C`. No current-density lifetime is claimed from 105 to 125 °C; that
stays open until a supported derating is recorded. The 1 µA junction ceiling has
no PDK basis: it is a project screening value meaning "no intended forward
conduction", not a qualified latch-up or injection limit.

Every run also reports, with `SWSOA = 1` or equivalent probing, each excursion
beyond an [MC] value that is within the S1 or S3 [PS] allowance. These do not
fail a row; each needs a written disposition at signoff.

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
| H4 | 0 V, both as a 0 V source and floating (S6 load) | connected at max | static, at a DC operating point, so floating internal nodes sit at their leakage values |

N is graded over G135. O and H1–H4 are graded over the five MOS corners × three
temperatures at `AVCC` max (15 points), with resistor corners as in 2.1.

S1–S5 apply to the whole of every case, including every plug, unplug and ramp
edge: S1–S4 and S5 (ii) at every instant, S5 (i) over the intervals of §4.2. S6
applies only to unpowered cases and only at the DC operating point of §4.2: its
pad-current limit to H2 and H3 at `VDD1V2` = 0 with `AVCC` held at max after the
edge, and to H4; its rail-rise limit only to the H4 variant with the source
disconnected and the 100 kΩ load. No S6 value is read during an edge.

The evidence lists, per device and terminal pair, the peak value, the case and
the point where it occurred, and per conductor the largest S5 (i) average with
its case, point and interval.

## 5. Active power boundary

`P = P_VDD1V2 + P_AVCC`, each the time average over at least 127 characters:

- `P_VDD1V2`: the mean `VDD1V2` pin voltage of the corner being reported `×` all
  current into the block's `VDD1V2` pins (encoders, serializers, clock
  distribution inside the block, pre-drivers, bias).
- `P_AVCC`: the mean `AVCC` source voltage of the corner being reported `×` all
  current drawn from the `AVCC` source: the four lanes' currents through the
  external terminations, plus any `AVCC` supply pin of the block (bias, cascode
  gate network).
- Each rail is counted at **its own actual voltage at that corner**, never at the
  nominal 1.20 V / 3.30 V: 40 mA drawn from `AVCC` at 3.465 V is 138.6 mW
  delivered, not 132 mW. At NOM the two means are 1.20 V and 3.300 V by
  definition (§2.1), so the P1 limit is unchanged; the G135 report required of
  the implementation uses each corner's own rail voltages.
- Excluded: PLL, pixel source, bandgap/reference generation outside the block
  (current it sources *into* the block is counted at that corner's `AVCC`
  voltage), IO ring not part of the block.

At NOM, with the nominal 10 mA per lane, `P_AVCC` output current alone is
`4 × 10 mA × 3.300 V = 132 mW`: 20 mW in the external terminations and 112 mW on
die. The 160 mW limit therefore leaves 28 mW for the core and bias; this is a
budget, not an estimate. Each contribution is counted once: the termination
power is part of `P_AVCC`, not added to it. Evidence reports `P_VDD1V2`, `P_AVCC`, the external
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
- **Extracted skew and timing (E3, E4, E5, T1):** section 3 limits on that netlist
  and on post-route parasitics; the evidence includes per-leg routed length,
  extracted R and C, and the measured skew.

A passing record names the commit, GDS and netlist hashes, PDK and tool
versions, commands, conditions, every point's result and raw report paths.
Records are append-only. A missing or non-converged point is not a pass.
