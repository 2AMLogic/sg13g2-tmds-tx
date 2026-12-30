# DR-0001: target specification

Status: proposed

Covers [`../target-spec.md`](../target-spec.md) (issue #1). It changes spec rows
and bounds, so it needs both an EE review and a market review, by reviewers who
authored neither the PR nor the design, on the same head; then operator
ratification with `2am/ratification` green. None of that has happened yet.

## Source revisions

| Source | Revision |
|---|---|
| This repository, README draft table | `53ecda411522404d7b5de78491e39bf0b6e9aa81` |
| IHP-Open-PDK | release v0.3.0; files and hashes in spec §4.1. Read from the worker's installed copy (`.fetched-version` = `0.3.0`); [`sg13g2-serdes` `sim/pdk.json`](https://github.com/2AMLogic/sg13g2-serdes/blob/8079f4ad17da724b15b98450ce8065bcb91b08df/sim/pdk.json) pins the release tarball |
| Sibling spec consulted for structure | `sky130-tmds-tx` `spec/target-spec.md` at `2a464b88cf940c6131150e0d932bd0b04cf946c1` (itself proposed) |
| DVI 1.0 (DDWG, 1999) | cited from the authoring agent's knowledge; **the document was not re-read** |

## Changes from the README draft

| # | Draft | Proposed | Why | Direction |
|---|---|---|---|---|
| 1 | Total active power `≤ 110 mW`, stretch `≤ 80 mW`, at `tt`, 27 °C | `P_VDD1V2 + P_AVCC ≤ 160 mW`, stretch `≤ 145 mW`, boundary in §5 | See below | **relaxed** |
| 2 | "250 Mb/s to 742.5 Mb/s per lane (3 data + 1 clock)" | the rate is for data lanes; the clock lane runs at `f_pix` | a DVI forwarded clock is one period per character | clarification |
| 3 | Lower endpoint "250 Mb/s (VGA `25.175 MHz`)" | range 25.000–74.25 MHz; 25.175 MHz (251.75 Mb/s) inside it | the two draft numbers differ | clarification |
| 4 | swing only | adds single-ended high `AVCC ± 10 mV`, off-state pad current `≤ 200 µA` | DC-coupled DVI levels; the second is derived from a 10 mV off level across 50 Ω | added |
| 5 | — | inter-pair skew `≤ 0.20 T_pix` (E4), clock duty 45–55 % (R2), digital timing (T1), DRC/LVS (V1, V2) | a four-lane transmitter is not usable or signable without them. 45–55 % is a project number, not a DVI citation | added |
| 6 | `\|VGS\| ≤ 1.65 / 3.3 V` (project rule) | full terminal-pair, junction, current and back-power limits (§4) | the rule covers gate-source only | tightened |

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

1. **Delivered power, 160 mW (proposed).** Measurable at the supply pins, and
   what a board has to provide. The 28 mW core-and-bias allowance has no
   simulation behind it.
2. **On-die dissipation, about 140 mW.** Better for thermal budgeting, but needs
   the external power subtracted by calculation. Reported, not graded.
3. **Keep 110 mW and count core power only.** Rejected: the number would no
   longer describe the draft's "including four tail currents".
4. **Keep 110 mW by running about 8 mA.** Rejected: on-die reading only, with
   the swing at its floor and no margin over corners.

The market reviewer should say whether 160 mW is acceptable for the product.

## Other decisions

- **Operating limits, not breakdown.** `BVDSS ≥ 5.3 V` is a leakage test, so it
  is not used. Consequence for design: with `AVCC` at 3.465 V and the core off,
  no oxide may see the whole pad voltage; a terminal held at 0 V against a
  3.465 V pad exceeds the 3.3 V limit by 165 mV. The topology that avoids this
  is left to design.
- **3.3 V for `L ≥ 0.6 µm`, 3.0 V below.** The process spec qualifies its 3.3 V
  statement by gate length. This may cost speed; if short HV devices are needed
  at 3.3 V, that needs better data and a new record.
- **LV 1.65 V** follows the process spec and the project rule, although the
  model card says 1.6 V. Excursions between the two need a disposition.
- **Junction 3.465 V on HV** although the model card says `VDB_MAX = 1.6 V`.
  A 1.6 V drain-bulk limit cannot coexist with a 3.3 V pad. This is the weakest
  limit in the spec and needs EE judgement.
- **S4 forward 0.3 V, S5 1 µA, S6 0.12 V** are project numbers with no PDK
  citation.
- **135-point grid** (supplies crossed independently), because pad stress and
  swing depend on both rails. Issue #2's 45-point harness selftest is a smaller,
  separate bring-up check.
- **300-sample rule** is chosen for a bounded, affordable statistical claim.
- **E1/E2 measure settled levels**, so overshoot does not inflate swing; SOA
  still sees the overshoot.

## Evidence needed before implementation signoff

Nothing below exists yet.

- Every row of spec §3 and every case of §4.3, recorded under §6.
- Harness and encoder bring-up (#2) and driver characterization (#3).
- Confirmation from IHP, or an EE disposition, of: the conflict between [PS] and
  [MC]; HV limits at −40 and 125 °C (the 3.3 V statement is at 27 °C); HV
  `V_DS`, `V_GD` and junction operating limits; hot-carrier, TDDB and NBTI
  lifetime, for which no data was found in the PDK.
- Current-density limits at 125 °C junction: [PS] §2.15 is for 105 °C and no
  derating is given. S5 as written does not prove lifetime at 125 °C.
- Confirmation that PSP model behaviour is valid in the unpowered and floating
  states of H2–H4, including leakage.
- Re-reading DVI 1.0 to confirm the control codes, levels, skew limits and the
  off-state level.
- RC extraction capability of `klt` for SG13G2, and a DRC deck coverage list.
- ESD (HBM/CDM) and latch-up targets: **not specified here**. They depend on the
  pad-ring choice and need their own record before tapeout.
- Clock-source jitter and the TMDS clock jitter limit: outside this block's
  stimulus; a system-level item with `sg13g2-pll`.
