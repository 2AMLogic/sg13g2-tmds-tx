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
  all-zeros characters), then one PRBS7 period, each lane at its own phase;
- lane c: the forwarded-clock character, five low bits then five high.

| Axis | Values |
|---|---|
| G135 | tt, ff, ss, sf, fs × −40, 27, 125 °C × `VDD1V2` 1.08, 1.20, 1.32 V × `AVCC` 3.135, 3.300, 3.465 V |
| Pixel rate | 74.25 MHz (742.5 Mb/s) and 25 MHz (250 Mb/s) |
| `C_load` | 1.5 pF, and 0 for the E2 lower bound |
| Bias | lo: `VREF` −1.5 %, `REXT` +1 %. hi: `VREF` +1.5 %, `REXT` −1 % |
| `clk_half` duty | lo 47 %, hi 53 % |

Bias and duty extremes are crossed (four combinations), so the grid is
135 × 2 × 2 × 4 = 2160 units in 16 requests of 135. The design has no on-die
resistor, so G135 has no resistor-corner axis. NOM adds five single units at
nominal bias and 50 % duty; one of them runs ten PRBS periods so that power is
averaged over 127 characters, the section 5 window.

## Files

| File | Role |
|---|---|
| `bench.py` | Stimulus, grid, and the deck composer. The deck measures in its own `.control` block and prints tagged lines |
| `reduce.py` | Turns a deck's output into the section 3 figures and grades each bound `met`, `marginal` or `missed` |
| `reference.py` | Independent check: recomputes levels (true median), edges and skew from a saved waveform |
| `run.py` | `plan`, `nominal`, `submit`, `collect` through `klt sim` deck-list requests |
| `record.py` | Writes the committed record from a collected run |
| `device_probe.py` | One DC sweep of an HV and an LV NMOS at a chosen corner: the measurement behind the output-stage choice in `design/README.md` |
| `records/` | Append-only records. A later record supersedes an earlier one by saying so; none is edited or deleted |

## Records

| Record | What ran | Outcome |
|---|---|---|
| [20270101-093126-b159b52](records/20270101-093126-b159b52.md) | All 2160 grid units on the batch fleet, plus the five NOM units | Every unit returned a complete result. No graded E1, E2, E3 or duty bound is missed or marginal. Schematic level; ratifies no row; S4 stays open |

## Run it

```sh
python3 -m unittest -v verification.test_tx_drv
python3 sim/tx-drv/run.py plan       # decks and requests under sim/tx-drv/_build/g135
python3 sim/tx-drv/run.py nominal    # five single units on this host
python3 sim/tx-drv/run.py submit     # 16 requests to the batch fleet
python3 sim/tx-drv/run.py collect    # points.csv and nominal.csv
python3 sim/tx-drv/record.py         # sim/tx-drv/records/<record-id>.md
```

Needs `klt` with a resolvable `ihp-sg13g2` PDK (models and the PSP103 OSDI
libraries) and ngspice 47 or newer. `submit` sends every multi-unit request to
the batch fleet with `--wait-for-capacity 600`; it never starts a grid of
simulations on the submitting host. `submit --only <request> ...` re-sends
chosen requests, and `collect` can be repeated as results arrive.
`run.py crosscheck <unit>` re-runs one grid unit on this host from the same
deck, so a record can say whether the fleet and this host agree. A unit takes
about 30 s of simulator time; the 127-character NOM unit takes about 10 min.

`record.py` refuses to run when the design or bench has uncommitted changes or
when the decks were planned from a different netlist, and it reports any
returned unit whose deck no longer matches what the revision composes.

## How a bound is graded

- **E1** uses every bit that follows a run of at least two equal bits. The
  spec's settled level is the median of the central 20 % of the bit. The deck
  reports that window's average, minimum and maximum. The average is graded;
  each NOM record states how far it is from the true median computed by
  `reference.py`. Because the median lies between the window's extremes, each
  E1 figure is repeated from the worse extreme. A bound that the average meets
  and the extreme does not is `marginal`, never `met`.
- **E2** measures 20 % to 80 % of the differential voltage between the lane's
  own plateau levels: (a) on the level-reference sequence, (b) on every PRBS
  edge. The lower bound is graded at both loads; the zero-load runs grade
  nothing else.
- **E3** is the time between the two pads' crossings of their own mid levels
  at every PRBS and clock-character transition. The limit is 0.15 UI, and also
  200 ps at 742.5 Mb/s.
- **R2 duty** is the high fraction of each clock-lane period, from the
  differential zero crossings.
- **Power** is `P_VDD1V2 + P_AVCC`, each rail at the point's own voltage,
  with the termination power and the on-die remainder reported separately. P1
  binds at NOM.

A run that does not reach the end of its deck, or lacks any measurement, is an
`error`, and a unit that returned nothing is `missing`. Neither is graded, and
both are counted in every table.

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
- E2(b) takes its thresholds from the level-reference plateaus. The records
  state how far the PRBS bits' settled levels are from them.
