# DR-0001: target specification

Status: PARTIALLY RATIFIED — section 0 of the spec says which parts

This decision adopts the [target specification](../target-spec.md) proposed in
[PR #4](https://github.com/2AMLogic/sg13g2-tmds-tx/pull/4) **in part**: the
definitions, corner grid, statistical rule, SOA scenario set, power boundary and
evidence tier of §§1, 2, 4.1, 4.3, 5 and 6 are ratified, and every numbered
requirement row of §3 and limit row of §4.2 stays proposed. Correction 11 below
records why.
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

The third column is what the spec now states, not what is ratified. Every §3 and
§4.2 number in it, including P1's 160 mW and S6's 200 µA, is a **proposed
target** (spec §0). Only the definitions in rows 2 and 3, which §1 also states,
are ratified, as test conditions.

| # | Draft | Target in this spec | Why | Direction |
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
  Without data from IHP the macro cannot sign off S4. S4 stays proposed and open;
  nothing in this record waives it.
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
against. The cited section did not support the named pattern. E2 bounds `t_r`/`t_f` from
both sides, so this correction is not a tightening or a relaxation: it changes
the stimulus and moves no bound. **No direction is claimed for the measured
`t_r`/`t_f`** (correction 12).

| # | Before | After | Why | Direction |
|---|---|---|---|---|
| 7 | E2 (a) reference stimulus: half-clock character `1111100000` on every lane, cited to DVI 1.0 §4.7.4 | E2 (a) reference stimulus: the level-reference sequence (alternating `1111111111` / `0000000000` at the serializer's 10-bit input, 10 UI per level) on the three data lanes, forwarded clock as specified, cited to DVI 1.0 §§4.7.1 and 4.7.4 | the cited section specifies the alternating sequence; 5 UI per level is a shorter settling interval than the reference measurement assumes | **stimulus correction**: the bound, conditions, stretch and evidence tier are untouched, and no direction is claimed for the resulting `t_r`/`t_f` (correction 12) |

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

## Corrections: partial ratification, edge-time direction, S6 window, per-bound corners, E3 conditions (EE review of head `5ef4663`)

The EE key's review of head `5ef4663` returned `request-changes` with findings
F1–F11. F1, F2 and F4–F9 each end in the same instruction — supply the extracted
driver, pre-driver, serializer, mismatch, timing, power, area and DRC/LVS
evidence, **or retain proposed status** for the rows concerned. That evidence
cannot be supplied from a target specification: no pad driver, pre-driver or
layout exists (#3 is the first of them). The earlier answer, that those rows are
implementation-signoff scope and are tracked in the "still missing" list below,
kept `Status: RATIFIED` over rows the review had graded
`insufficient-evidence`, and did not answer the instruction. Corrections 11–15
answer it.

| # | Before | After | Why | Direction |
|---|---|---|---|---|
| 11 | `Status: RATIFIED` on the whole spec and on this record | partial ratification: new spec §0 ratifies §§1, 2, 4.1, 4.3, 5, 6 and leaves every §3 row and every §4.2 row **proposed** (EE F1, F2, F4–F9) | the repository's ratification rule allows marking only the ratified rows. 21 of the 23 rows the EE reviewed were graded `insufficient-evidence`, in every case for evidence that cannot exist before a driver and a layout do. Ratifying a number ahead of the measurement that sets it is what the review objected to | **narrowed**. No limit value, condition, stretch value or evidence tier changes. Fewer rows carry ratified status than before, so the claim this record makes is strictly weaker; nothing is waived and no open item closes |
| 12 | §1 of this record and change 7's direction cell: a longer settled level "can only lengthen" the measured `t_r`/`t_f`, moving margin toward E2's upper bound and away from its 75 ps lower bound | the directional claim is removed. Change 7 is recorded as a stimulus correction that moves no bound and claims no direction for the resulting `t_r`/`t_f` (EE F3) | the claim assumed a monotone settling response. With ringing, overshoot or pre-driver memory a longer plateau changes both the settled reference levels that normalize the 20–80 % window and the edge trajectory inside it, so the measured time can move either way. Nothing in this project has demonstrated monotone settling for this circuit, and no such circuit exists yet to demonstrate it on | **correction of an unsound claim**. The corrected DVI stimulus and the E2 bounds are kept; only the unsupported assertion about the direction of the change goes |
| 13 | §4.2 S6 "each pad sinks `≤ 200 µA` in DC", with §4.3 applying that limit to hot-plug cases H2 and H3 | S6 gets an explicit probe and settled grading window in §4.2: current into the block's pad terminal with external `C_load` and series-inductance displacement current excluded, read only after settling (the settling rule is replaced by correction 16), and §4.3 states that no S6 value is read during a plug, unplug or ramp edge (EE F10) | the 200 µA limit comes from 10 mV across 50 Ω, a DC leakage figure, but §4.3 graded it inside H2, whose 1 ns plug edge drives `1.5 pF × 3.465 V / 1 ns = 5.20 mA` through the pad node — 26 × the limit — from the external load capacitor alone, with no leakage path involved. The row would have failed on displacement current in every implementation | **ambiguity removed**. The 200 µA and 0.12 V numbers and the cases S6 applies to are unchanged; what is measured, where, and when is now stated. Edge transients stay graded, by S1–S5 (correction 17 says over which interval) |
| 14 | §2.3: 300 samples at NOM "and the two G135 points with the smallest margin for that row (one against each bound of a two-sided row)" | corner selection is per **bound**: the row's observables are enumerated (E1 has three two-sided observables, hence six bounds), the worst-margin G135 point is taken for each, coincident points are deduplicated and run once, and the evidence records which bounds each surviving point covers. The confidence statement is scoped to the sampled point and bound, and quotes the one-sided 95 % figure as 0.994 % (EE F2) | "the two G135 points ... for that row" assumed one two-sided observable per row. E1's low level, high level and differential swing can each be limited at a different corner, so two points cannot cover six bounds. The unscoped "below 1 % at 95 % confidence" also read as a claim about the row rather than about the point that was sampled | **changed**, and the confidence claim is narrower. As first written this could sample fewer distinct points than before; correction 18 restores the old minimum. The sample count, the all-300 rule and the 3-sigma margin rule are unchanged |
| 15 | §3 E3 conditions: "G135; section 2.3; extracted pair routing to the pads" | adds the graded rates and the stimulus: G135 at 74.25 and 25 MHz, with the 200 ps bound graded at 74.25 MHz only and the `0.15 UI` bound at both, PRBS on the data lanes and the forwarded-clock character on the clock lane as in E2 (b) (EE F11) | every other G135 row named its rates; E3 named none, and §3.1 sends the reader back to the row for them. Two extracted benches could grade different edges and both call themselves E3 | **ambiguity removed**. The `0.15 UI` and 200 ps numbers are unchanged, and the row already tied 200 ps to 742.5 Mb/s. They are two bounds there, not one (correction 19) |

F4–F9 ask for benches and reports of a pad driver, serializer, netlist and
layout. With those rows now proposed, each one's evidence is the record that
ratifies it, per row, under §6. The EE review's per-row notes are the starting
list for that evidence. Nothing in F1–F11 was dismissed as out of scope.

## Corrections: S6 DC value, S5 intervals, mismatch selection, status labels (reviews of head `77b56e1`)

The Judge and EE reviews of `77b56e1` found that some of the rules added by
corrections 13–15 could still give a wrong or ambiguous verdict. No limit value
moves in any of these.

| # | Before | After | Why | Direction |
|---|---|---|---|---|
| 16 | S6 could be read from a transient once every pad current and the rail changed by less than 1 % over 1 µs, as the mean of that 1 µs | S6 is graded only on a converged DC operating point. For H2 and H3 the solution starts from the end of that case's transient. No transient value is graded (Judge finding 1, EE F10 at `5ef4663`) | a small slope does not bound the remaining error. 1.3 µA into 100 kΩ with 100 pF on the rail passes that window at 118.8 mV (0.95 % change from 24 to 25 µs); its operating point is 130 mV, above the 0.12 V limit. Reproduced in ngspice | **tightened**: a failing rail can no longer pass. The 200 µA and 0.12 V numbers are unchanged |
| 17 | S5 limited average conductor current, while §4.2 and correction 13 called all of S1–S5 instantaneous. No averaging interval was given | S5 is split into (i) conductors, averaged over an interval §4.2 states for repeating, static and edge stimuli, and (ii) junction forward conduction, at every instant. The average is of `\|i(t)\|`. Depletion charging current is not forward conduction (Judge finding 2) | a pulse at twice the limit for a quarter of a period averages half the limit, so two benches could reach opposite verdicts. [PS] bases its values on electromigration (note A.v) and gives no interval or pulse rating, so the intervals are project rules. An edge is averaged over no more than its own duration so that idle time cannot dilute it | **ambiguity removed**, by the stricter reading where the old text allowed two. The [PS] values and 1 µA are unchanged |
| 18 | §2.3 took the worst G135 point per bound, and G135 fixes `C_load` at 1.5 pF. After deduplication a row could be left with NOM and one corner | a bound is one limit in one declared condition (rate, `C_load`, measurement), listed per row in §2.3. Each row keeps at least two distinct G135 points other than NOM (EE F1, Judge finding 3) | E2 also grades its 75 ps floor at `C_load` = 0, which a 1.5 pF search never samples. For E3, one corner could be worst at both rates, leaving fewer points than the rule before correction 14, which took the two smallest margins | **tightened**, at the cost of more Monte Carlo runs: it keeps every point correction 14 would select and at least two G135 points besides NOM per row, the number required before correction 14. Those two need not be the same two the older rule would pick. The sample count, all-300 rule and 3-sigma rule are unchanged |
| 19 | §2.3: E3 "has one bound at each graded rate"; correction 15: 200 ps "is a restatement of `0.15 UI`" | E3 has three bounds: `0.15 UI` at each rate and 200 ps at 74.25 MHz (EE F2) | `0.15 UI` at 742.5 Mb/s is 202.0 ps, so 200 ps is a separate bound, 1 % tighter | **correction of fact** |
| 20 | §2.3 did not say how its rule relates to a yield target | §2.3 states that no `target_yield` is declared. This record keeps that and states what it leaves open, below (EE F3) | the sibling `gf180-tmds-tx` [DR-0021](https://github.com/2AMLogic/gf180-tmds-tx/blob/f1d94cf4b6da007b6b2baff8b46cbd5a359bf495/spec/decisions/0021-mismatch-yield-target.md) (proposed) grades the similar rows as a yield fraction | **disclosure** |
| 21 | the draft-comparison table headed its values "Ratified", including 160 mW and 200 µA; §1 and §2.1 carry the same numbers as the proposed R1 and R2 | the column is headed "Target in this spec". §0 says §§1 and 2 are test conditions, not achieved ratings, and that #3 uses the ratified methods now with the row numbers as proposed targets (Judge finding 4, market F5) | a reader could take a proposed number as ratified | **labels only** |

**Divergence from the sibling's yield rule (correction 20).** §2.3 passes or
fails a run on zero failures in 300 samples plus a 3-sigma margin. DR-0021
instead declares a `target_yield` and uses the lower end of `klt yield`'s
two-sided 95 % Clopper-Pearson interval. The two figures for 300 clean samples
differ for that reason: 99.006 % one-sided (the 0.994 % in §2.3) and 98.778 % in
`klt yield`. With no target, `klt yield` returns `reported`, which by DR-0021's
account does not cover a ratified row, so the statistical-evidence tier item
stays unmet for E1–E3 however the samples fall. At a target of 0.99 it returns
`fail` for 300 clean samples and asks for 368. The record that ratifies E1–E3
must either declare a target and a sample count that supports it or justify
going without one.

`verification/test_spec_status.py` now requires the exact status `**proposed**`
on every numbered row and rejects an empty, missing or unknown one, with negative
cases for each (Judge finding 5).

## Product limitations (market reviews of heads `a78a331` and `77b56e1`)

- The 74.25 MHz (720p60) ceiling is below DVI single link's 165 MHz.
- E3 sits at the DVI limit, not at the tighter skew some shipping parts state.
- No ESD target and no output clock-jitter limit yet (below).
- P1 includes the 20 mW burnt in the sink terminations and excludes the PLL, so
  it is not comparable with a whole-chip supply current without saying so.
- The −40 to 125 °C range is junction temperature, not ambient.
- S6's 200 µA matches the DVI off level. The market review reports a shipping
  part at 45 µA or less unpowered.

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
- The EE reviews ask for pad-driver and serializer benches, pinned design
  snapshots, corner and mismatch results, stress traces, model/RTL/netlist
  captures, timing, power, area, DRC and LVS reports. No pad driver, pre-driver
  or layout exists, so that evidence cannot be supplied with this target spec.
  Every row of §3 and §4.2 is therefore **proposed** (spec §0, correction 11),
  and each is ratified only by the later record that carries its evidence:
  - R1, R2, E1–E5: extracted macro benches through the real pre-driver,
    serializer output stage and routed pairs, per-row G135 results, per-bound
    mismatch points with seeds, pad duty and documented clock-to-data phase
    (EE F1, F2, F11), and for E1–E3 the yield-target decision of correction 20;
  - D1: all reachable running-disparity states crossed with all 256 bytes, on
    RTL **and** the synthesized netlist (EE F4);
  - D2, D3, R2: the four serialized outputs captured at the pads through reset
    and restart at the graded rates, not one lane reconstructed from its two
    parallel DDR inputs (EE F5);
  - T1: generated-clock and crossing constraints, three-corner post-route STA,
    and extracted G135 results for the custom paths (EE F6);
  - P1: both rails measured with four active lanes at the §5 boundary, with the
    core and bias draw inside the 28 mW allowance accounted once (EE F7);
  - A1, V1, V2: bounding dimensions, deck coverage and a full-macro comparison,
    all tied to one GDS hash (EE F8);
  - S1–S6: per-device and per-conductor results over every §4.3 case, with the
    S5 intervals and S6 DC operating point of §4.2 (EE F9, F10).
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
