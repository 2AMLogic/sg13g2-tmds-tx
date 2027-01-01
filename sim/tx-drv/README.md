# TX output path bench (tx-drv)

Characterizes the four-lane output path in [`design/`](../../design/README.md)
at schematic level against the **proposed** targets of
[`spec/target-spec.md`](../../spec/target-spec.md) section 3: E1 levels, E2
edges, E3 intra-pair skew, R2 clock-lane duty, and the section 5 power split.
Its records ratify no spec row.

## What runs

One ngspice deck per unit. The deck instantiates the `klt netlist` export
`design/netlist/tmds_tx_drv.spice` with:

- 50 Ω from each pad to `AVCC`, and `C_load` (1.5 pF or none) to ground;
- ideal half-rate data and `clk_half` sources into the real final 2:1
  serializer stage and pre-driver;
- lanes 0 to 2: the level-reference sequence (five alternating all-ones and
  all-zeros characters), then PRBS7 with distinct lane offsets;
- lane c: the forwarded-clock character, five low bits then five high.

| Axis | Values |
|---|---|
| G135 | tt, ff, ss, sf, fs × −40, 27, 125 °C × `VDD1V2` 1.08, 1.20, 1.32 V × `AVCC` 3.135, 3.300, 3.465 V |
| Pixel rate | 74.25 MHz (742.5 Mb/s) and 25 MHz (250 Mb/s) |
| `C_load` | 1.5 pF, and 0 for the E2 lower bound |
| Bias | lo: `VREF` −1.5 %, `REXT` +1 %. hi: `VREF` +1.5 %, `REXT` −1 % |
| `clk_half` duty | lo 47 %, hi 53 % |

The four combinations of bias and duty give 135 × 2 × 2 × 4 = 2160 units.
The design has no on-die resistor, so G135 has no resistor-corner axis.
Loaded grid units run ten PRBS7 periods (1270 bits or 127 characters).
For these longer transients each MOS corner has its own request, giving
40 requests of 27 units. The eight zero-load requests each contain 135
one-period units for E2's lower bound. NOM adds four short local runs at
nominal bias and 50 % duty, plus one 127-character run at 74.25 MHz and
1.5 pF for power.

## Files

| File | Role |
|---|---|
| `bench.py` | Stimulus and deck composer. Saves pad waveforms and measures power, bias and device stress |
| `waveform.py` | Validates and reads ngspice binary pad waveforms |
| `reduce.py` | Turns a deck's output into the section 3 figures and grades each bound `met`, `marginal` or `missed` |
| `reference.py` | Independently samples 201 points per window and checks levels, each E2 phase and direction, and skew |
| `run.py` | `plan`, `nominal`, `submit`, `collect` through `klt sim` deck-list requests |
| `record.py` | Revalidates and remeasures the original outputs to write the record |
| `device_probe.py` | One DC sweep of an HV and an LV NMOS at a chosen corner: the measurement behind the output-stage choice in `design/README.md` |
| `records/` | Append-only records. A later record supersedes an earlier one by saying so; none is edited or deleted |

## Records

| Record | What ran | Outcome |
|---|---|---|
| [20270101-100345-6eb99ba](records/20270101-100345-6eb99ba.md) | Five NOM runs and a separate ten-period sf corner check | All six local runs met the measured bounds. Fleet uploads failed before launch, leaving all 2160 grid results missing and section 2.3 margins unknown. |
| [20270101-093126-b159b52](records/20270101-093126-b159b52.md) | All 2160 grid units on the batch fleet, plus the five NOM units | **Superseded.** The original measurement mixed stimulus intervals, used window means and reported short grid power averages. Do not use these margins for section 2.3 selection. |

## Run it

```sh
python3 -m unittest -v verification.test_tx_drv
python3 sim/tx-drv/run.py plan       # decks and requests under sim/tx-drv/_build/g135
python3 sim/tx-drv/run.py nominal    # five single units on this host
python3 sim/tx-drv/run.py submit     # 48 requests to the batch fleet
python3 sim/tx-drv/run.py collect    # points.csv, nominal.csv and crosschecks.csv
python3 sim/tx-drv/record.py         # sim/tx-drv/records/<record-id>.md
```

Use ngspice 47 or newer and `klt sim` with deck-list support. The
[revision used for D1](../../flow/README.md#d1-encoder-synthesis) supports
the direct requests here. It rejects `--portable-paths` and its
`--batch-set` preflight expects a different request format. Set `PDK_ROOT`
to the parent of the [prepared `ihp-sg13g2` directory](../README.md#prepare-the-models)
with its models and PSP103 OSDI libraries.

`plan` requires an empty directory. To keep multiple runs, pass
`--work <directory>` before each `run.py` subcommand and to `record.py`.
`submit` needs the fleet provision script (`KLT_BATCH_PROVISION_SCRIPT`)
and the configured AWS submission profile. Each request uses
`--backend batch --wait-for-capacity 600`. Up to six run concurrently by
default. Retry selected requests with `submit --only <request> ...` using
names from `manifest.json`. Retries move prior outputs into `previous-*`
under the work directory before launch.

`run.py crosscheck <unit>` runs one grid deck locally for comparison. For
example, the loaded sf corner checked in review can be reproduced with

```sh
python3 sim/tx-drv/run.py crosscheck sf_125c_1.08v_3.465v_f74p25_c1p5p_bhi_dlo_x10
```

Local checks are recorded separately from fleet coverage. Repeat `collect`
as results arrive. To replace an earlier record, run
`record.py --supersedes <record-id>` after committing the bench and design.

## Which results can be graded

Both collection and recording require the unit's `unit.json` and matching
entry in `report.json` to show a successful execution. The executed deck
digest and included netlist digest must match the planned files and the
current revision. The reducer reads only the two declared outputs,
`pads.raw` and `scalars.txt`, after checking their SHA-256 hashes against
the completion record. Console logs and scratch CSVs supply no measurements.

Missing, duplicate or nonfinite scalar values, incomplete traces, missing
edges, extra crossings and failed identity checks produce an `error` row.
A unit with no result or artifacts is `missing`. Neither status earns a grade.
The record keeps one row per planned grid unit even when a request fails.

## How a bound is graded

After the initial character, bits 10–49 form the reference interval.
Bit 50 opens the PRBS interval for all lanes, including the forwarded clock.
The last PRBS bit is 176 in a short run and 1319 in a long run. Padding
for the serializer never enters the measurements.

- **E1** uses every PRBS bit following at least two equal bits, including
  changes after a run. Over the central 20 % of each bit, the reducer finds
  the time median of each pad voltage and of their difference. It integrates
  the time spent below a voltage on the linearly interpolated waveform, so
  adaptive solver steps carry their actual durations. The worst bit counts.
  The conservative columns show window extrema. A median within limits with
  an extreme outside them is flagged `marginal`.
- **E2** measures the 20 % to 80 % crossing interval on the differential
  waveform. Each lane establishes its own low and high levels by averaging
  the per-bit medians for each polarity. E2(a) uses bits from the third bit
  onward in each reference plateau. E2(b) uses the qualifying PRBS bits of
  E1. Each transition belongs to exactly one interval. Rise and fall extrema
  are kept separately. At zero load only the lower bound is graded.
- **E3** measures the separation of the individual pad 50 % crossings on
  every transition during E2(b), using the pads’ own settled levels. The
  limit is 0.15 UI and also 200 ps at 742.5 Mb/s.
- **R2 duty** is the high fraction of each complete clock-lane period,
  measured at differential zero crossings.
- **Power** is `P_VDD1V2 + P_AVCC`, each rail at its own voltage. The report
  lists both rails, termination power and the on-die remainder separately.
  Only ten-period runs provide power figures. P1 binds at NOM.

## Known limits

- Schematic only: no routing, pad, ESD or package parasitics. Routed
  intra-pair skew, E4, E5, conductor currents and every row's section 6
  evidence need the extracted macro.
- No mismatch runs yet (spec section 2.3) and none of the section 4.3 SOA
  cases. The device-voltage monitors in the records are observations during
  normal switching, not SOA results.
- The encoders, the RTL serializer and the clock distribution are not in the
  bench, so its `P_VDD1V2` is a lower part of the block's.
- Data and `clk_half` timing are assumed (100 ps edges, data 400 ps after the
  rising `clk_half` edge), not taken from extracted digital timing.
- Every run starts from a DC operating point. Bias start-up and loop stability
  are not exercised.
- The largest solver step is UI/32. It was chosen from a one-off NOM
  comparison with a 10 ps run (edges within 4 ps, levels within 0.27 mV) that
  was not retained.
