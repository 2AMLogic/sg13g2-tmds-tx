# DR-0001: target specification

Status: RATIFIED

This decision adopts the full [target specification](../target-spec.md)
proposed in [PR #4](https://github.com/2AMLogic/sg13g2-tmds-tx/pull/4).
It takes effect when the ratifying PR merges with both review keys satisfied
on its final head. The EE and market reviewers must be distinct and must have
authored neither the PR nor the design. A new push requires both reviews again.
The operator has a 24-hour post-merge veto.

## Source revisions

| Source | Revision |
|---|---|
| This repository, README draft table | `53ecda411522404d7b5de78491e39bf0b6e9aa81` |
| IHP-Open-PDK | release v0.3.0; files and hashes in spec §4.1. Read from the worker's installed copy (`.fetched-version` = `0.3.0`); [`sg13g2-serdes` `sim/pdk.json`](https://github.com/2AMLogic/sg13g2-serdes/blob/8079f4ad17da724b15b98450ce8065bcb91b08df/sim/pdk.json) pins the release tarball |
| Sibling spec consulted for structure | `sky130-tmds-tx` `spec/target-spec.md` at `2a464b88cf940c6131150e0d932bd0b04cf946c1` (itself proposed) |
| DVI 1.0 (DDWG, 1999) | cited from the authoring agent's knowledge; not re-read by the author. The EE and market reviews of head `a78a331` report reading it and confirming the D2 constants; E2 (b) and §4.3/§4.7.4 citations come from the EE review |

## Changes from the README draft

| # | Draft | Ratified | Why | Direction |
|---|---|---|---|---|
| 1 | Total active power `≤ 110 mW`, stretch `≤ 80 mW`, at `tt`, 27 °C | `P_VDD1V2 + P_AVCC ≤ 160 mW`, stretch `≤ 145 mW`, boundary in §5 | See below | **relaxed** |
| 2 | "250 Mb/s to 742.5 Mb/s per lane (3 data + 1 clock)" | the rate is for data lanes; the clock lane runs at `f_pix` | a DVI forwarded clock is one period per character | clarification |
| 3 | Lower endpoint "250 Mb/s (VGA `25.175 MHz`)" | range 25.000–74.25 MHz; 25.175 MHz (251.75 Mb/s) inside it | the two draft numbers differ | clarification |
| 4 | swing only | adds single-ended high `AVCC ± 10 mV`, off-state pad current `≤ 200 µA` | DC-coupled DVI levels; the second is derived from a 10 mV off level across 50 Ω | added |
| 5 | — | inter-pair skew `≤ 0.20 T_pix` (E4), clock duty 45–55 % (R2), digital timing (T1), DRC/LVS (V1, V2) | a four-lane transmitter is not usable or signable without them. 45–55 % is a project number, not a DVI citation | added |
| 6 | `\|VGS\| ≤ 1.65 / 3.3 V` (project rule) | full terminal-pair, junction, current and back-power limits (§4), 3.0 V HV / 1.6 V LV wherever [PS] does not state a value | the rule covers gate-source only | tightened |

Rise/fall, intra-pair skew, swing, supplies, temperature and area bounds are
unchanged.

### Power reconciliation

Each current-steering lane draws its tail current from `AVCC` through a sink
termination. With 10 mA per lane: supply-delivered 132 mW; on-die
`4 × 10 mA × (3.3 − 0.5 V) = 112 mW`; external resistors 20 mW. So 110 mW is
exceeded before any core power, whether the boundary is "delivered by the
supplies" or "dissipated on die". At the lowest current the swing row allows
(8 mA) the output alone is 105.6 mW delivered (92.8 mW on die), leaving at most
4.4 mW (17.2 mW) for everything else and no swing margin. The draft's 80 mW
stretch is below the delivered figure at any legal swing.

Options considered:

1. **Delivered power, 160 mW (selected).** Measurable at the supply pins, and
   what a board has to provide. The 28 mW core-and-bias allowance has no
   simulation behind it.
2. **On-die dissipation, about 140 mW.** Better for thermal budgeting, but needs
   the external power subtracted by calculation. Reported, not graded.
3. **Keep 110 mW and count core power only.** Rejected: the number would no
   longer describe the draft's "including four tail currents".
4. **Keep 110 mW by running about 8 mA.** Rejected: on-die reading only, with
   the swing at its floor and no margin over corners.

The proposal's market review accepted 160 mW as a supply budget for the macro.
P1 grades NOM only. The implementation must also report power across G135 so
integrators can see the draw at other corners. [Market review of `165423a`](https://github.com/2AMLogic/sg13g2-tmds-tx/pull/4#issuecomment-8252204422)

## Other decisions

- **Operating limits, not breakdown.** `BVDSS ≥ 5.3 V` is a leakage test, so it
  is not used.
- **[PS] only where it speaks** (EE F1, F11). 3.3 V applies to HV `V_GS` at
  27 °C (NMOS from 0.6 µm, PMOS from 0.5 µm) and 1.65 V to LV `V_GS` at 125 °C.
  Other pairs and temperatures take the [MC] 3.0 / 1.6 V ceiling. Consequence
  for design: with `AVCC` at 3.465 V and the core off, a terminal held at 0 V
  against the pad exceeds 3.0 V by 465 mV. The topology that avoids this is left
  to design.
- **HV junctions are open, not limited** (EE F2). The earlier 3.465 V came from
  the sink supply, not from junction data, and was removed. [MC] flags 1.6 V; a
  3.3 V DC-coupled pad on a substrate-bulk NMOS exceeds it in normal operation.
  Without data from IHP the macro cannot sign off S4. Ratifying this spec accepts
  that open item; it does not waive it.
- **Current lifetime claimed to 105 °C only** (EE F3). The electrical rows still
  hold to 125 °C.
- **Rail-rise test needs a disconnected source** (EE F4). A driven rail cannot
  be held to 0.12 V.
- **E4 split into E4 and E5** (EE F6). A legal character boundary may carry no
  data transition, and a differential crossing can hide one-leg delay. E4 now
  compares single-ended data legs on an aligned forwarded-clock stimulus; E5
  keeps the former clock-lane bound of 0.20 `T_pix` as a phase deviation.
- **Macro allocations, not TP2 compliance** (EE F12, F13). TP2 eye, network and
  clock-jitter allocation (DVI Table 4-4, 0.25 UI) are
  [issue #7](https://github.com/2AMLogic/sg13g2-tmds-tx/issues/7).
- **S4 forward 0.3 V, S5 1 µA, S6 0.12 V** are project numbers with no PDK
  citation.
- **135-point grid** (supplies crossed independently), because pad stress and
  swing depend on both rails. Issue #2's 45-point harness selftest is a smaller,
  separate bring-up check.
- **300-sample rule** is chosen for a bounded, affordable statistical claim.
- **E1/E2 measure settled levels**, so overshoot does not inflate swing; SOA
  still sees the overshoot.

The EE review of the final proposal asked which mismatch criterion governs.
Section 2.3 requires zero failures in 300 samples and a margin of at least
three sample standard deviations at each bound. The review also asked where
digital and custom timing paths meet. The T1 implementation evidence must
identify those paths under §3.1. [EE review of `165423a`](https://github.com/2AMLogic/sg13g2-tmds-tx/pull/4#issuecomment-8252257496)

## Correction: E2 reference stimulus (EE review of head `5d0405e`)

The ratification review found E2 measurement (a) cited DVI 1.0 §4.7.4 while
naming the half-clock character `1111100000` as the reference stimulus. That
pattern holds each level for 5 UI; the reference sequence of DVI 1.0
§§4.7.1 and 4.7.4 alternates all-ones and all-zeros characters and holds each
level for 10 UI, which is the settling interval the 20–80 % edge is normalized
against. The cited section did not support the named pattern. E2 bounds
`t_r`/`t_f` from both sides, so this correction is not a tightening: it changes
the stimulus, and the longer settled level it brings can only move a measured
edge toward the upper bound and away from the lower one.

| # | Before | After | Why | Direction |
|---|---|---|---|---|
| 7 | E2 (a) reference stimulus: half-clock character `1111100000` on every lane, cited to DVI 1.0 §4.7.4 | E2 (a) reference stimulus: the level-reference sequence (alternating `1111111111` / `0000000000` at the serializer's 10-bit input, 10 UI per level) on the three data lanes, forwarded clock as specified, cited to DVI 1.0 §§4.7.1 and 4.7.4 | the cited section specifies the alternating sequence; 5 UI per level is a shorter settling interval than the reference measurement assumes | **stimulus correction, no universal direction**: the bound is untouched, and a longer settled level can only lengthen the measured `t_r`/`t_f`, which reduces margin to E2's upper bound while increasing it to the 75 ps lower bound |

No numeric bound moved: E2 stays `75 ps ≤ t_r, t_f ≤ 0.40 UI` with the same
conditions, stretch and evidence tier, and measurement (b) is untouched.

Section 1 now names both stimuli, so correcting E2 does not silently change the
skew and phase tests: the five-low/five-high character stays the forwarded
clock's own pattern and the aligned project stimulus for E4 and E5, and the
**level-reference sequence** is used only by E2 (a). E4 and E5 name it
explicitly. Change 9 below renames that character the **forwarded-clock
character**; “half-clock” appears above only as the wording this correction
replaced.

## Correction: reference levels, encoder reachability, power report (review of head `dabb89a`)

Three corrections, none of which moves a numeric bound.

| # | Before | After | Why | Direction |
|---|---|---|---|---|
| 8 | §1 and this record: “neither all-ones nor all-zeros is in the encoder's output code set”, so the level-reference sequence must be injected at the serializer's 10-bit input | both characters are reachable from the pixel interface; §1 records the vector `00 00 FE 00 FE …` → `100 3FF 000 3FF 000 …` and names direct serializer injection a bench choice | the claim was false against the pinned `rtl/tmds_encoder.v` (evidence below) | **correction of fact**; no bound, condition or evidence tier changes, and one more legitimate bench option is allowed |
| 9 | E2 (a): “0 % and 100 % levels taken as the settled levels of that sequence”, applied to all four lanes | each lane's 0 %/100 % levels come from that lane's own waveform: data lanes from the level-reference sequence's 10 UI plateaus, the clock lane from its forwarded-clock-character 5 UI plateaus. §1 stops calling the five-low/five-high waveform “half-clock”, since DVI uses “half clock” for the alternating data stimulus | §1 sends the level-reference sequence on the data lanes only, so “that sequence” had no settled level on the clock lane. E1 admits a 1.2 Vpp data lane beside a 0.8 Vpp clock lane, whose 20–80 % thresholds differ (±360 mV vs ±240 mV); applying one lane's thresholds to the other's edge could change its verdict | **ambiguity removed**. The bound, conditions, stretch and evidence tier are unchanged; the clock lane now has exactly one defined pair of thresholds instead of none or two |
| 10 | §5: `P_VDD1V2` = `1.20 V × I`, `P_AVCC` = `3.30 V × I` at every corner | each rail's mean actual voltage at the corner being reported `×` its current | fixed nominal multipliers under-report delivered power away from NOM: 40 mA from `AVCC` at 3.465 V is 138.6 mW delivered, reported as 132 mW. The G135 power report this record requires of the implementation is meant to show what the supply delivers | **reporting definition corrected**. P1 still grades `≤ 160 mW` at NOM only, where the means are 1.20 V and 3.300 V by definition, so the graded number is unchanged; off-NOM *reported* power rises with the rail |

Evidence for change 8 — the pinned encoder at `rtl/SHA256SUMS`, driven in Icarus
with `de` high after reset (four-clock pipeline latency):

```
drive=00  tmds=100
drive=fe  tmds=3ff
drive=00  tmds=000
drive=fe  tmds=3ff
drive=00  tmds=000
```

Both reference characters appear, and repeating `00`/`FE` sustains the sequence
through the normal pixel interface, so an end-to-end bench can produce E2 (a)'s
stimulus without reaching into the serializer. E4 and E5 keep the
forwarded-clock character at the serializer input; that choice is unaffected.

## Product limitations (market review of head `a78a331`)

- The 74.25 MHz (720p60) ceiling is below DVI single link's 165 MHz.
- E3 sits at the DVI limit, not at the tighter skew some shipping parts state.
- No ESD target yet (below).

## Evidence needed before implementation signoff

Already on `main`, from the harness and encoder bring-up (#2), as recorded in
[`verification/records/20261230-e157f67.md`](../../verification/records/20261230-e157f67.md):

- a cocotb + Icarus functional regression of the pinned encoder and serializer
  RTL against an independent Python reference of DVI 1.0 §3.3 (no timing
  closure);
- an SG13G2 ngspice/OSDI transient of an `sg13_hv_nmos` pair into 50 Ω to
  `AVCC`, with an ideal 10 mA tail and ideal gate pulses, over 45 PVT points.

These are bring-up checks. Neither is recorded here as closing any spec row: the
pair is a harness fixture, not the pad driver. The items below are still missing.

- Every row of spec §3 and every case of §4.3, recorded under §6.
- Driver characterization (#3).
- The EE review's F7–F10 ask for pad-driver and serializer benches, pinned
  design snapshots, corner and mismatch results, stress traces, model/RTL/netlist
  captures, timing, power, area, DRC and LVS reports. No pad driver,
  pre-driver or layout exists, so that evidence cannot be supplied with this
  target spec; every such row stays unmet until its evidence is recorded.
- For any HV junction with reverse bias above 1.6 V, S4 stays open until a
  decision record cites a qualified operating limit covering that bias.
- Confirmation from IHP, or an EE disposition, of: the conflict between [PS] and
  [MC]; HV limits at −40 and 125 °C (the 3.3 V statement is at 27 °C); HV
  `V_DS`, `V_GD` and junction operating limits; hot-carrier, TDDB and NBTI
  lifetime, for which no data was found in the PDK.
- Current-density limits at 125 °C junction: [PS] §2.15 is for 105 °C and no
  derating is given. S5 claims no lifetime above 105 °C.
- Confirmation that PSP model behaviour is valid in the unpowered and floating
  states of H2–H4, including leakage.
- Re-reading DVI 1.0 to confirm the control codes, levels, skew limits and the
  off-state level.
- RC extraction capability of `klt` for SG13G2, and a DRC deck coverage list.
- ESD (HBM/CDM) and latch-up targets: **not specified here**. They depend on the
  pad-ring choice and need their own record before tapeout.
- TP2 eye, pad-to-connector network and TMDS clock jitter:
  [issue #7](https://github.com/2AMLogic/sg13g2-tmds-tx/issues/7), with
  `sg13g2-pll` for the clock source.
