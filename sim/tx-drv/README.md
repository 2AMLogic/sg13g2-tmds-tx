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
| `run.py` | `plan`, `nominal`, `submit`, `fetch`, `crosscheck`, `collect` through `klt sim` deck-list requests |
| `models-v0.3.0.json` | SHA-256 of every ngspice library the decks load, taken from the upstream IHP-Open-PDK `v0.3.0` tag |
| `record.py` | Revalidates and remeasures the original outputs to write the record |
| `device_probe.py` | One DC sweep of an HV and an LV NMOS at a chosen corner: the measurement behind the output-stage choice in `design/README.md` |
| `records/` | Append-only records. A later record supersedes an earlier one by saying so; none is edited or deleted |

## Records

| Record | What ran | Outcome |
|---|---|---|
| [20270101-180441-1cea7c1](records/20270101-180441-1cea7c1.md) | Both duties at the 25 MHz zero-load limiting point and the provisional 74.25 MHz point, through 2 ps | All 14 completed local checks met the E2 minimum. At 2 ps the shortest 74.25 MHz edge was 79.41 ps. Both 25 MHz runs at that step failed to converge. No additional fleet coverage. |
| [20270101-162826-fb87095](records/20270101-162826-fb87095.md) | The 17 saved fleet jobs, 999 of 2160 grid units | **Partial.** All 999 units verified with no missed or marginal bound. The 540 zero-load units at 25 MHz are complete. The other margins and the grid power range are provisional. |
| [20270101-155423-2a5908f](records/20270101-155423-2a5908f.md) | Both clock duties at one ff point, two rates, UI/32, 5 ps and 4 ps | All 12 local checks met the E2 minimum. Different duties gave the shortest reference and PRBS falls at UI/32 at both rates. No additional fleet coverage. |
| [20270101-151224-0c5c44d](records/20270101-151224-0c5c44d.md) | Five NOM runs and 15 local corner checks with controlled startup | 19 verified runs, no missed or marginal bounds. The 25 MHz run at 2 ps failed to converge. A pad reached 3.46723 V at 3.465 V AVCC. No fleet results were available. |
| [20270101-135605-2bcaf66](records/20270101-135605-2bcaf66.md) | Local zero-load solver checks at 25 and 74.25 MHz | At a 5 ps step the fastest edges measured 80.36 and 79.60 ps respectively. The 25 MHz check at 2 ps failed to converge. This supplement adds no fleet coverage. |
| [20270101-100345-6eb99ba](records/20270101-100345-6eb99ba.md) | Five NOM runs and a separate ten-period sf corner check | All six local runs met the measured bounds. Fleet uploads failed before launch, leaving all 2160 grid results missing and section 2.3 margins unknown. |
| [20270101-093126-b159b52](records/20270101-093126-b159b52.md) | All 2160 grid units on the batch fleet, plus the five NOM units | **Superseded.** The original measurement mixed stimulus intervals, used window means and reported short grid power averages. Do not use these margins for section 2.3 selection. |

## Resume the corrected G135 sweep

The [24 saved job IDs](g135-20270101.jobs.json) cover 1404 planned units.
The [partial record](records/20270101-162826-fb87095.md) holds the verified
results of 17 of these jobs, 999 units. The other 7 jobs were launched
later and are not in a record yet. The 24 requests without a job cover
756 units, including 621 with 1.5 pF loads.
Use a host runtime with the batch submission profile. A session container
without that profile can validate the plan offline, but cannot fetch or
submit jobs. Before starting the download, check the configured route
with a read of one saved job. This launches nothing.

```sh
klt sim --job-status klt-sim-178c370bf762 --format json
```

For a fresh work directory, import the IDs before submitting so these
requests do not launch twice.

```sh
set -e
python3 sim/tx-drv/run.py plan
python3 sim/tx-drv/run.py fetch --jobs sim/tx-drv/g135-20270101.jobs.json
python3 sim/tx-drv/run.py collect --workers 2
```

`fetch` waits for jobs that are still running. Check for 1404 verified grid
units, including 945 zero-load and 459 loaded units. If klt reports
`batch_launch_credentials` on attach, use a host with the configured
`batch-runner-submit` profile. Keep the existing IDs.
Once the saved results have been checked, launch the remaining requests.

```sh
set -e
python3 sim/tx-drv/run.py submit
python3 sim/tx-drv/run.py fetch
python3 sim/tx-drv/run.py nominal
python3 sim/tx-drv/run.py collect --workers 2
```

Allow at least 20 minutes for each round of launches and do not stop
`submit` partway, because that also ends the launches in progress. On a host
limited to one CPU, six parallel launches needed about seven minutes for
their first attempt, which left time for one retry. Cancel refused jobs
with `klt sim <request>.request.json --cancel <job id>`, using the ID in the
launch log under `submit/`. A refused job can keep holding fleet capacity.

Resume at the failed command in the same directory. Keep the updated
`jobs.json` when changing hosts. Repeat `submit` after capacity refusals
and `fetch` after download failures. Plain `fetch` can run in a second
terminal while `submit` waits for capacity. Repeat it after the last launch.
`collect` and `record.py` each remeasure every returned waveform. One loaded
unit takes about 0.4 s of CPU time, and several times that on a busy host.
Both accept `--workers 2`. On a host limited to one CPU, downloading
17 jobs took 4 minutes and measuring their 999 units took another 3.
Two workers do not help there. Do not run local simulations during
`collect` or `record.py` under such a limit. With four CPUs,
`collect --workers 2` measured 1026 units in about a minute.

Investigate any missing or unusable rows. At each rate, `collect` lists
the units that limit the four zero-load bounds (rise and fall in each
of E2(a) and E2(b)) and the other clock duty at each limiting point.
Check for 540 of 540 verified zero-load units at
each rate, then [repeat every listed unit at finer steps](#check-the-solver-step).
The list is provisional while any zero-load result at that rate is missing
or unusable.
Append the complete sweep with
`python3 sim/tx-drv/record.py --workers 2 --supersedes 20270101-162826-fb87095`.
Include any missed or marginal bounds.

## Run it

```sh
python3 -m unittest -v verification.test_tx_drv
python3 sim/tx-drv/run.py plan       # decks and requests under sim/tx-drv/_build/g135
python3 sim/tx-drv/run.py nominal    # five single units on this host
python3 sim/tx-drv/run.py submit     # launch 48 requests on the batch fleet
python3 sim/tx-drv/run.py fetch      # wait for the jobs and download them
python3 sim/tx-drv/run.py collect    # points.csv, nominal.csv and crosschecks.csv
python3 sim/tx-drv/record.py         # sim/tx-drv/records/<record-id>.md
```

Use ngspice 47 or newer. Set `PDK_ROOT` to the parent of the
[prepared `ihp-sg13g2` directory](../README.md#prepare-the-models)
with its models and PSP103 OSDI libraries.

**klt client.** The most recent local duty checks used `klt`
0.10.19.dev34+ge8c7982bef20 (klayout-tools commit `e8c7982bef20`).
Fleet jobs need a client with the same major and minor
version as the fleet runner, which was 0.10.9 for the 17 recorded jobs.
The [revision used for D1](../../flow/README.md#d1-encoder-synthesis) is
0.9.x. The runner refuses it with exit 87 before simulating, so do not use
it here. Use a client whose reports list `output_sha256` for each unit and, for
local runs, `host_resolved_files`.

`plan` requires an empty directory. To keep multiple runs, pass
`--work <directory>` before each `run.py` subcommand and to `record.py`.
`submit` needs the fleet provision script (`KLT_BATCH_PROVISION_SCRIPT`)
and the configured AWS submission profile. It launches each request with
`--submit-only --wait-for-capacity 600`, up to six at a time, and saves each
job id in `jobs.json` as soon as the job starts. Jobs keep running after
`submit` exits. Run `submit` again after refused launches: it skips every
request that already has a job. To relaunch a request, for example after its
job failed, name it with `submit --only <request> ...` using names from
`manifest.json`. Its earlier job id stays in `jobs.json` until the new launch
is accepted. An empty `--only` is refused.

Before the first launch, `submit` checks the manifest against the current
grid and the planned netlist against the export in `design/netlist/`. It
regenerates the selected decks and request JSON in memory and compares
them with the planned files byte for byte. A missing or
changed file stops the whole selection without rewriting the plan or job IDs.
Use a fresh work directory after changing the design or stimulus.

`fetch` downloads the jobs in `jobs.json` that have not been downloaded yet.
To collect from another host, check out the same bench, run `plan` there and
pass the launching host's file with `fetch --jobs <file>`. A work directory
has one process lock for submissions and imports. These writers wait
for each other. Without `--jobs`, `fetch` reads the last atomically saved
list immediately. It picks up later launches on the next invocation.
If klt stops waiting before a job ends, `fetch` fails and the request stays
`missing`. The next `fetch` attaches to the same job and launches nothing.
An unknown or repeated request name, an invalid job ID, a conflict with a
saved ID or an invalid `--only` selection cancels the entire import before
any download. Use a fresh plan to import a different set of jobs for the
same requests.

Every execution is published as a new directory `out/<request>/<number>/`
that is never changed afterwards, including failed ones. Downloads that
finish together each get their own number. `collect` and
`record.py` read `jobs.json` once and answer each grid request only with a
download of the job saved there, whichever download finished last. A request
whose saved job has not been downloaded counts as `missing`. Local requests
use their newest run. Every row and all job metadata come from that one choice.

`run.py crosscheck <unit>` runs one grid deck locally for comparison. For
example, the loaded sf corner checked in review can be reproduced with

```sh
python3 sim/tx-drv/run.py crosscheck sf_125c_1.08v_3.465v_f74p25_c1p5p_bhi_dlo_x10
```

Local checks are recorded separately from fleet coverage. Repeat `collect`
as results arrive. To replace an earlier record, run
`record.py --supersedes <record-id>` after committing the bench and design.

## Check the solver step

Grid and NOM decks use a maximum transient step of UI/32 (125 ps at
25 MHz and 42.088 ps at 74.25 MHz). At zero load, run the same unit
locally first, then change only the maximum step. For example, check both
duties at the same ff point and both rates with

```sh
for unit in ff_27c_1.32v_3.135v_f74p25_c0_bhi_dlo ff_27c_1.32v_3.135v_f74p25_c0_bhi_dhi \
            ff_27c_1.32v_3.135v_f25_c0_bhi_dlo ff_27c_1.32v_3.135v_f25_c0_bhi_dhi
do
    python3 sim/tx-drv/run.py crosscheck "$unit"
    for step in 5 4
    do
        python3 sim/tx-drv/run.py crosscheck "$unit" --max-step-ps "$step"
    done
done
python3 sim/tx-drv/run.py collect
```

For the grid, use the full list printed by `collect` at both rates.
It selects each bound before rounding, groups the bounds by unit and
includes both duties once per point and bias. A unit listed only for
the other clock duty contributes no additional grid result.
Checking only the fastest edge at a rate can leave other bounds unchecked.
Steps of 20, 10 and 2 ps are also available. At 25 MHz and both duties
in this example, ngspice 47 aborted the 2 ps checks at 489.4 ns. Each
incomplete trace gets an error and no grade.
Each step has its own request, deck, attempt history and
`crosschecks.csv` row. A blank `max_step_ps` means UI/32. Only an
identical deck enters the local versus fleet comparison.

The record shows the fastest edge at each step. In the section 2.3 table
it also places the finer edge time and margin beside each zero-load
bound for the **same unit, E2 phase and direction**. If another checked
unit is faster at the same step, the row says **limiting unit changed**
and names it. Check both clock duties at each limiting point, because
the faster duty can change with the step. A different unit
may limit each bound. A missing or failed check at either duty leaves
that step marked `unchecked`. Repeat such checks before using that
margin to select mismatch corners. The local checks never replace
the grid values or add coverage.

## Which results can be graded

Both collection and recording require the unit's `unit.json` and matching
entry in `report.json` to show a successful execution. The executed deck
digest and included netlist digest must match the planned files and the
current revision. The reducer reads only the two declared outputs,
`pads.raw` and `scalars.txt`, after checking their SHA-256 hashes against
the completion record. Console logs and scratch CSVs supply no measurements.

`report.json` and `unit.json` must also describe the same execution. They must
agree on the output and netlist hashes, on the model files or worker PDK stamp,
and on every other field both carry. A report from another run of the same deck
is an error, even if its models are the pinned ones.

The deck hash does not cover ngspice startup. A single `option reltol=0.01`
can change the fastest edge. The bench checks startup in three places.

- On both backends, klt must report exactly `set num_threads=1` in the
  executing host's generated lines. Each verified row lists them in
  `ngspice_init`. These lines alone do not describe all the options ngspice read.
- The deck needs no auxiliary inputs. Both `unit.json`'s `key.inputs` and
  the report row's `input_sha256` must be empty objects. A staged
  `.spiceinit` could otherwise append options after klt's generated lines.
- For local NOM and corner checks, `SPICE_SCRIPTS` points to a private copy
  of the harness's [empty system startup file](../harness/ngspice-scripts/spinit).
  The collector checks that copy and the actual unit `.spiceinit` and records
  `spinit_sha256`. Rerun any older local attempts that lack the copy.

The fleet worker reports its generated lines but does not attest its system
`spinit`. A local versus fleet comparison shows how the measurements agree
for a byte-identical deck. It cannot establish identical system startup.
Use the local UI/32 control for solver-step comparisons.

The executed models must be IHP-Open-PDK v0.3.0 (spec sections 2.1 and 4.1).
`record.py` requires the model pins, bench code and design to match HEAD.
A fleet result needs the worker's own PDK stamp to be the one for that
release, and is refused if klt reports a stamp mismatch. A local result
needs the SHA-256 of every library it loaded to equal `models-v0.3.0.json`.
A fleet report that lists file hashes must pass that check too. The OSDI
files are compiled after installation, so the record lists their hashes but
no pin covers them.

Missing, duplicate or nonfinite scalar values, incomplete traces, missing
edges, extra crossings up to the end of the last PRBS bit, malformed
metadata and failed identity checks produce an `error` row.
A unit with no result or artifacts is `missing`, as is a fleet unit whose
report does not name the saved job. Neither status earns a grade.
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
  normal switching. `pad_max_v` is the highest sample over all eight pad
  traces, including switching overshoot above AVCC. S4 remains open.
- The encoders, the RTL serializer and the clock distribution are not in the
  bench, so its `P_VDD1V2` is a lower part of the block's.
- Data and `clk_half` timing are assumed (100 ps edges, data 400 ps after the
  rising `clk_half` edge), not taken from extracted digital timing.
- Every run starts from a DC operating point. Bias start-up and loop stability
  are not exercised.
- UI/32 can overstate the zero-load margin. At 25 MHz and 53 % duty above,
  the fastest edge fell from 86.99 ps at UI/32 to 80.36 ps at 5 ps.
  A single NOM comparison cannot bound solver sensitivity across G135.
