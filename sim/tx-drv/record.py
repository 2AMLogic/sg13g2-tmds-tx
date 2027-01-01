#!/usr/bin/env python3
"""Write the committed record of one tx-drv bench run.

    python3 sim/tx-drv/record.py [--work sim/tx-drv/_build/g135]

Reads `points.csv` and `nominal.csv` from the work directory (`run.py collect`
writes them) and the `klt sim` reports beside the returned units, then writes

    sim/tx-drv/records/<record-id>.md          the record
    sim/tx-drv/records/<record-id>/points.csv  one row per requested G135 unit
    sim/tx-drv/records/<record-id>/nominal.csv the NOM runs
    sim/tx-drv/records/<record-id>/fleet.json  how each request ran

Records are append-only: an id that exists is never overwritten. Every
requested unit appears in `points.csv` as `ok`, `error` or `missing`, and a
bound that a unit misses is printed as missed.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))

import bench  # noqa: E402
import reduce  # noqa: E402
import reference  # noqa: E402
import run  # noqa: E402

RECORD_ID_RE = re.compile(r"^\d{8}-\d{6}-[0-9A-Za-z]+$")
T = reduce.TARGETS


def load_csv(path: Path) -> list[dict]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def value(row: dict, key: str) -> float | None:
    text = row.get(key, "")
    return float(text) if text not in ("", None) else None


def ok_rows(rows: list[dict]) -> list[dict]:
    return [row for row in rows if row["status"] == "ok"]


def select(rows: list[dict], rate: float, loaded: bool) -> list[dict]:
    return [row for row in rows
            if float(row["rate_mhz"]) == rate and (float(row["c_load_pf"]) > 0) == loaded]


def extreme(rows: list[dict], keys: tuple[str, ...], pick) -> tuple[float, str] | None:
    """Worst value over rows and columns, with the unit it came from."""
    found = [(value(row, key), row["unit"]) for row in ok_rows(rows) for key in keys
             if value(row, key) is not None]
    return pick(found, key=lambda item: item[0]) if found else None


def counts(rows: list[dict], grade_key: str) -> dict:
    out = {"met": 0, "marginal": 0, "missed": 0, "no result": 0}
    for row in rows:
        if row["status"] != "ok":
            out["no result"] += 1
        elif grade_key in row.get("missed", "").split():
            out["missed"] += 1
        elif grade_key in row.get("marginal", "").split():
            out["marginal"] += 1
        else:
            out["met"] += 1
    return out


def fmt(found, scale: float, digits: int, unit: str) -> str:
    if found is None:
        return "no result"
    return f"{found[0] * scale:.{digits}f} {unit} (`{found[1]}`)"


def count_cells(tally: dict) -> str:
    return " | ".join(str(tally[k]) for k in ("met", "marginal", "missed", "no result"))


def bound_rows(rows: list[dict], rate: float) -> list[str]:
    """One table line per graded bound for one pixel rate."""
    ui = 1.0 / (rate * 1e6 * 10)
    loaded, zero = select(rows, rate, True), select(rows, rate, False)
    e3_limit = T["e3_max_ui"] * ui
    if rate == 74.25:
        e3_limit = min(e3_limit, T["e3_max_s_74"])
    lines = []

    def two_sided(label, stem, key, limits, scale, digits, unit):
        lo = extreme(loaded, (f"{stem}_min_v",), min)
        hi = extreme(loaded, (f"{stem}_max_v",), max)
        lo_c = extreme(loaded, (f"{stem}_min_cons_v",), min)
        hi_c = extreme(loaded, (f"{stem}_max_cons_v",), max)
        cons = ("no result" if lo_c is None else
                f"{lo_c[0] * scale:.{digits}f} to {hi_c[0] * scale:.{digits}f} {unit}")
        lines.append(f"| {label} | {limits[0] * scale:g} to {limits[1] * scale:g} {unit} | 1.5 pF | "
                     f"min {fmt(lo, scale, digits, unit)}; max {fmt(hi, scale, digits, unit)} | "
                     f"{cons} | {count_cells(counts(loaded, key))} |")

    two_sided("E1 low, `AVCC − V_low`", "e1_low_drop", "E1_low", T["e1_low_drop_v"], 1e3, 1, "mV")
    two_sided("E1 high, `V_high − AVCC`", "e1_high_err", "E1_high", T["e1_high_err_v"], 1e3, 2, "mV")
    two_sided("E1 differential, peak to peak", "e1_diff_pp", "E1_diff", T["e1_diff_pp_v"], 1e3, 1, "mV")
    for group, name in (("a", "level-reference sequence"), ("b", "PRBS7, every edge")):
        fast_keys = (f"e2{group}_tr_min_s", f"e2{group}_tf_min_s")
        slow_keys = (f"e2{group}_tr_max_s", f"e2{group}_tf_max_s")
        for subset, load in ((loaded, "1.5 pF"), (zero, "0")):
            lines.append(f"| E2({group}) fastest edge, {name} | ≥ {T['e2_min_s'] * 1e12:g} ps | {load} | "
                         f"{fmt(extreme(subset, fast_keys, min), 1e12, 1, 'ps')} | — | "
                         f"{count_cells(counts(subset, f'E2{group}_min'))} |")
        lines.append(f"| E2({group}) slowest edge, {name} | ≤ {T['e2_max_ui'] * ui * 1e12:.1f} ps "
                     f"(0.40 UI) | 1.5 pF | {fmt(extreme(loaded, slow_keys, max), 1e12, 1, 'ps')} | — | "
                     f"{count_cells(counts(loaded, f'E2{group}_max'))} |")
    lines.append(f"| E3 intra-pair skew (schematic, no routing) | ≤ {e3_limit * 1e12:.1f} ps | 1.5 pF | "
                 f"{fmt(extreme(loaded, ('e3_skew_max_s',), max), 1e12, 1, 'ps')} | — | "
                 f"{count_cells(counts(loaded, 'E3'))} |")
    lo = extreme(loaded, ("r2_duty_min",), min)
    hi = extreme(loaded, ("r2_duty_max",), max)
    lines.append(f"| R2 clock-lane duty | {T['r2_duty'][0] * 100:g} to {T['r2_duty'][1] * 100:g} % | 1.5 pF | "
                 f"min {fmt(lo, 100, 2, '%')}; max {fmt(hi, 100, 2, '%')} | — | "
                 f"{count_cells(counts(loaded, 'R2_duty'))} |")
    return lines


def missed_breakdown(rows: list[dict]) -> list[str]:
    """Every (bound, rate, load) with a missed or marginal unit, by corner."""
    lines = []
    for state in ("missed", "marginal"):
        groups: dict[tuple, list[dict]] = {}
        for row in ok_rows(rows):
            for key in row.get(state, "").split():
                groups.setdefault((key, row["rate_mhz"], row["c_load_pf"]), []).append(row)
        for (key, rate, load), members in sorted(groups.items()):
            by = lambda col: ", ".join(  # noqa: E731
                f"{name} {sum(1 for m in members if m[col] == name)}"
                for name in sorted({m[col] for m in members}, key=lambda s: (len(s), s)))
            lines.append(
                f"- **{key} {state}** at {rate} MHz, {float(load):g} pF: {len(members)} units. "
                f"Process: {by('process')}. Temperature (°C): {by('temp_c')}. "
                f"VDD1V2 (V): {by('vdd1v2')}. AVCC (V): {by('avcc')}. "
                f"Bias: {by('bias')}. Duty: {by('duty')}.")
    return lines


def condition_table(rows: list[dict], fleet: dict) -> list[str]:
    lines = ["| Request | Rate (MHz) | C_load (pF) | Bias | Duty | Requested | ok | error | missing | "
             "Units with a missed bound | Fleet job | Job result |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    by_cond: dict[str, list[dict]] = {}
    for row in rows:
        by_cond.setdefault(_point(row).cond_id, []).append(row)
    for cond, members in by_cond.items():
        n = lambda s: sum(1 for m in members if m["status"] == s)  # noqa: E731
        job = fleet.get(cond, {})
        first = members[0]
        lines.append(
            f"| `{cond}` | {first['rate_mhz']} | {float(first['c_load_pf']):g} | {first['bias']} | "
            f"{first['duty']} | {len(members)} | {n('ok')} | {n('error')} | {n('missing')} | "
            f"{sum(1 for m in members if m.get('missed'))} | {job.get('job_id') or '—'} | "
            f"{job.get('status') or 'no report returned'} |")
    return lines


def fleet_summary(work: Path, conds: list[str]) -> dict:
    """What `klt sim` reported for each request: job, counts, versions, model files."""
    out = {}
    for cond in conds:
        path = work / "out" / cond / "report.json"
        if not path.exists():
            continue
        report = json.loads(path.read_text())
        env = report.get("environment", {})
        remote = env.get("remote") or {}
        hashes = {}
        for unit in report.get("units", []):
            files = (unit.get("host_resolved_files") or {}).get("sha256") or {}
            digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
            hashes.setdefault(digest, {"units": 0, "files": files})["units"] += 1
        out[cond] = {
            "status": report.get("status"), "backend": report.get("backend"),
            "unit_count": report.get("unit_count"), "passed": report.get("passed"),
            "errored": report.get("errored"), "timed_out": report.get("timed_out"),
            "job_id": remote.get("job_id") if isinstance(remote, dict) else None,
            "engine_version": env.get("engine_version"), "klt_version": env.get("klt_version"),
            "remote": _remote(remote) if isinstance(remote, dict) else {},
            "model_file_sets": [m for m in hashes.values() if m["files"]],
        }
    return out


def _remote(remote: dict) -> dict:
    """The parts of a fleet report that identify the job, its host and its PDK."""
    keep = ("job_id", "provider", "instance_type", "lifecycle", "state", "exit_code",
            "elapsed_seconds", "runner_klt_version", "client_klt_version",
            "runner_compatibility", "client_submitted_at", "client_launched_at",
            "client_collected_at", "capacity_wait", "models_lib_comparison")
    out = {k: remote[k] for k in keep if k in remote}
    worker = remote.get("worker_environment") or {}
    simulator = worker.get("simulator") or {}
    out["worker"] = {
        "pdk": worker.get("pdk"), "cpu_model": worker.get("cpu_model"),
        "simulator_sha256": simulator.get("binary_sha256"),
        "simulator_banner": (simulator.get("version_banner") or "").strip().splitlines()[1:2],
        "pdk_stamp_comparison": worker.get("pdk_stamp_comparison"),
    }
    return out


def crosschecks(work: Path) -> list[dict]:
    """Grid units that `run.py crosscheck` also ran on the submitting host."""
    points = {p.unit_id: p for p in run.grid_points()}
    rows = []
    for local in sorted((work / "out").glob("xcheck_*/*/stdout.bin")):
        unit = local.parent.name
        point = points.get(unit)
        fleet = run.unit_dir(work, point, point.cond_id) / "stdout.bin" if point else None
        if fleet is None or not fleet.exists():
            continue
        a = reduce.worst(reduce.reduce_run(point, local.read_text(errors="replace")))
        b = reduce.worst(reduce.reduce_run(point, fleet.read_text(errors="replace")))
        numeric = [k for k, v in a.items() if isinstance(v, (int, float))]
        rows.append({"unit": unit, "figures": len(numeric),
                     "identical": sum(1 for k in numeric if a[k] == b[k]),
                     "largest_relative_difference": max(
                         (abs(a[k] - b[k]) / max(abs(a[k]), abs(b[k]), 1e-30) for k in numeric),
                         default=0.0)})
    return rows


def reference_checks(work: Path) -> list[dict]:
    """In-deck reduction against the waveform reference, for NOM runs that kept a rawfile."""
    rows = []
    for point in run.nominal_points():
        unit = work / "out" / f"nom_{point.unit_id}" / point.unit_id
        raw, stdout = unit / "pads.raw", unit / "stdout.bin"
        if not (raw.exists() and stdout.exists()):
            continue
        reduced = reduce.reduce_run(point, stdout.read_text(errors="replace"))
        diff = reference.compare(point, reduced, raw)
        rows.append({"unit": point.unit_id, **diff})
    return rows


def capacity_refusals(work: Path) -> tuple[int, str]:
    total, sample = 0, ""
    for log in sorted(work.glob("submit-*.log")):
        for line in log.read_text(errors="replace").splitlines():
            if "batch_no_capacity" in line:
                total += 1
                sample = sample or line.split(" -- ", 1)[-1][:236].rsplit(" ", 1)[0] + " …"
    return total, sample


def git(*argv: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *argv], capture_output=True,
                          text=True, check=False).stdout.strip()


def nominal_table(nominal: list[dict]) -> list[str]:
    head = ["| Run | E1 low (mV) | E1 high (mV) | Differential (mV) | Edges (a) (ps) | Edges (b) (ps) | "
            "Skew (ps) | Duty (%) | Missed | Marginal |", "|---|---|---|---|---|---|---|---|---|---|"]
    for row in nominal:
        if row["status"] != "ok":
            head.append(f"| `{row['unit']}` | {row['status']}: {row['note']} | | | | | | | | |")
            continue
        v = lambda key, scale: value(row, key) * scale  # noqa: E731
        head.append(
            f"| `{row['unit']}` | {v('e1_low_drop_min_v', 1e3):.1f} to {v('e1_low_drop_max_v', 1e3):.1f} | "
            f"{v('e1_high_err_min_v', 1e3):.2f} to {v('e1_high_err_max_v', 1e3):.2f} | "
            f"{v('e1_diff_pp_min_v', 1e3):.1f} to {v('e1_diff_pp_max_v', 1e3):.1f} | "
            f"{min(v('e2a_tr_min_s', 1e12), v('e2a_tf_min_s', 1e12)):.1f} to "
            f"{max(v('e2a_tr_max_s', 1e12), v('e2a_tf_max_s', 1e12)):.1f} | "
            f"{min(v('e2b_tr_min_s', 1e12), v('e2b_tf_min_s', 1e12)):.1f} to "
            f"{max(v('e2b_tr_max_s', 1e12), v('e2b_tf_max_s', 1e12)):.1f} | "
            f"{v('e3_skew_max_s', 1e12):.1f} | {v('r2_duty_min', 100):.2f} to {v('r2_duty_max', 100):.2f} | "
            f"{row.get('missed') or 'none'} | {row.get('marginal') or 'none'} |")
    return head


def power_section(nominal: list[dict], rows: list[dict]) -> list[str]:
    lines = []
    long_runs = [r for r in ok_rows(nominal) if int(float(r["averaged_bits"])) >= 1270]
    if long_runs:
        r = long_runs[0]
        mw = lambda key: value(r, key) * 1e3  # noqa: E731
        total = mw("p_total_w")
        verdict = "met" if total <= T["p1_max_w"] * 1e3 else "**missed**"
        lines += [
            f"NOM, 742.5 Mb/s, 1.5 pF, run `{r['unit']}`, averaged over "
            f"{int(float(r['averaged_bits']))} bits (127 characters, the section 5 window):",
            "",
            "| Quantity | Value (mW) |", "|---|---|",
            f"| `P_VDD1V2` (1.20 V × current into the `vdd` pin) | {mw('p_vdd1v2_w'):.3f} |",
            f"| `P_AVCC` (3.300 V × all current drawn from the AVCC source) | {mw('p_avcc_w'):.3f} |",
            f"| External termination power (part of `P_AVCC`) | {mw('p_termination_w'):.3f} |",
            f"| On-die power, `P` minus termination power | {mw('p_on_die_w'):.3f} |",
            f"| of which dissipated in the external `REXT` | {mw('p_rext_external_w'):.3f} |",
            f"| **`P = P_VDD1V2 + P_AVCC`** | **{total:.3f}** |",
            "",
            f"Against the proposed P1 target of {T['p1_max_w'] * 1e3:g} mW this is {verdict} "
            f"for the blocks in the bench only. The AVCC supply pin (bias cell) draws "
            f"{value(r, 'i_avcc_pin_a') * 1e3:.3f} mA of the `P_AVCC` current.",
        ]
    else:
        lines.append("The 127-character NOM power run returned no result, so this record has no "
                     "figure to set against P1.")
    loaded = [r for r in ok_rows(rows) if float(r["c_load_pf"]) > 0]
    if loaded:
        hi = extreme(loaded, ("p_total_w",), max)
        lo = extreme(loaded, ("p_total_w",), min)
        lines += ["",
                  f"Over the returned G135 units at 1.5 pF, `P` (each rail at its own voltage, "
                  f"averaged over one 127-bit PRBS period, which is shorter than the section 5 "
                  f"window) runs from {fmt(lo, 1e3, 1, 'mW')} to {fmt(hi, 1e3, 1, 'mW')}. "
                  f"P1 binds at NOM only; these are reported, not graded."]
    return lines


def stress_section(rows: list[dict]) -> list[str]:
    good = ok_rows(rows)
    if not good:
        return ["No G135 unit returned, so there is nothing to report here."]
    items = [
        ("Pad cascode (`sg13_hv_nmos`, L = 0.45 µm) `V_DS`, maximum", ("casc_vds_v",), max, "S2 3.0 V"),
        ("Pad cascode `V_GD` (pad above gate), maximum", ("casc_vgd_v",), max, "S2 3.0 V"),
        ("Cascode source = LV switch drain to ground, maximum", ("mid_max_v",), max, "S3 1.6 V"),
        ("Cascode source to ground, minimum", ("mid_min_v",), min, "—"),
        ("LV switch gate to ground, maximum", ("gate_max_v",), max, "S3 1.6 V / 1.65 V at 125 °C"),
        ("LV switch gate to ground, minimum", ("gate_min_v",), min, "—"),
        ("Tail node to ground, maximum", ("tail_max_v",), max, "S3 1.6 V"),
    ]
    lines = ["| Monitor | Worst over returned units | Proposed section 4.2 value it relates to |",
             "|---|---|---|"]
    for label, keys, pick, limit in items:
        lines.append(f"| {label} | {fmt(extreme(good, keys, pick), 1, 3, 'V')} | {limit} |")
    return lines


def write_record(work: Path, when: dt.datetime, out_root: Path) -> Path:
    rows, nominal = load_csv(work / "points.csv"), load_csv(work / "nominal.csv")
    manifest = json.loads((work / "manifest.json").read_text())
    netlist_sha = run.sha256(run.DUT)
    if manifest["dut_netlist_sha256"] != netlist_sha:
        raise SystemExit("the decks in the work directory were planned from a different netlist")
    if git("status", "--porcelain", "--", "design", "sim/tx-drv/bench.py", "sim/tx-drv/reduce.py",
           "sim/tx-drv/run.py", "sim/tx-drv/reference.py"):
        raise SystemExit("design or bench has uncommitted changes; commit before recording")
    sha = git("rev-parse", "HEAD")
    record_id = f"{when.strftime('%Y%m%d-%H%M%S')}-{sha[:7]}"
    assert RECORD_ID_RE.match(record_id)
    record_md, record_dir = out_root / f"{record_id}.md", out_root / record_id
    if record_md.exists() or record_dir.exists():
        raise SystemExit(f"record {record_id} exists; records are append-only")
    fleet = fleet_summary(work, manifest["requests"])
    checks = reference_checks(work)
    cross = crosschecks(work)
    refusals, refusal_text = capacity_refusals(work)

    total = len(rows)
    n = lambda s: sum(1 for r in rows if r["status"] == s)  # noqa: E731
    stale = [r["unit"] for r in rows if r["status"] != "missing"
             and r["deck_sha256"] != hashlib.sha256(bench.compose(_point(r)).encode()).hexdigest()]
    any_missed = sum(1 for r in ok_rows(rows) if r.get("missed"))
    any_marginal = sum(1 for r in ok_rows(rows) if r.get("marginal") and not r.get("missed"))
    nominal_fleet = fleet_summary(work, [f"nom_{p.unit_id}" for p in run.nominal_points()])
    reports = list(fleet.values()) + list(nominal_fleet.values())
    engines = sorted({str(v["engine_version"]) for v in reports if v.get("engine_version")})
    klts = sorted({str(v["klt_version"]) for v in reports if v.get("klt_version")})
    model_sets = {json.dumps(m["files"], sort_keys=True)
                  for v in reports for m in v["model_file_sets"]}
    listed = sum(1 for v in reports if v["model_file_sets"])
    runners = sorted({str(v["remote"]["runner_klt_version"]) for v in fleet.values()
                      if v["remote"].get("runner_klt_version")})
    stamps = sorted({json.dumps([w["pdk"].get("stamp_text"), (w["pdk"].get("install") or {}).get("sha256")])
                     for v in fleet.values()
                     for w in [v["remote"].get("worker") or {}] if w.get("pdk")})

    md = [
        f"# {record_id}", "",
        "**Status**: characterization at schematic level. **This record ratifies no spec row** "
        "and is no part of any row's section 6 evidence.",
        "**Experiment**: tx-drv, issue #3 part 1 (schematic and G135). Mismatch (part 2) and the "
        "section 4.3 SOA cases (part 3) are not in this record.",
        f"**Written (UTC)**: {when.isoformat(timespec='seconds')}",
        f"**Design and bench revision**: `{sha}`",
        f"**Netlist**: `design/netlist/{bench.DUT_NETLIST}`, SHA-256 `{netlist_sha}` "
        "(`klt netlist` export of `design/tmds_tx_drv.sch`)", "",
        "## What was run", "",
        "The device under test is the four-lane output path in `design/`: per lane the final "
        "2:1 serializer stage, the pre-driver, an LV steering pair with its tail, and "
        "`sg13_hv_nmos` cascodes as the open-drain pad devices; one shared bias cell. Each pad "
        "has 50 Ω to AVCC and `C_load`. Lanes 0 to 2 carry the level-reference sequence and "
        "then PRBS7 (lane offsets 0, 41 and 83 bits); lane c carries the forwarded-clock "
        "character. The half-rate data and `clk_half` come from ideal sources and pass through "
        "the real final serializer stage and pre-driver.", "",
        f"Requested: G135 (5 MOS corners × 3 temperatures × 3 `VDD1V2` × 3 `AVCC` = 135 points; "
        f"the design has no on-die resistor, so there is no resistor-corner axis) × 2 pixel "
        f"rates (74.25 and 25 MHz) × 2 loads (1.5 pF and 0) × both extremes of the bias and of "
        f"the `clk_half` duty taken together in all four combinations = **{total} units** in "
        f"{len(manifest['requests'])} requests. Bias extremes: `VREF` 1.050 V ∓ 1.5 % with "
        f"`REXT` 4.2 kΩ ± 1 % (lo = least current, hi = most). Duty extremes: 47 % and 53 %.", "",
        "## Coverage", "",
        f"**{n('ok')} of {total} requested units returned a complete result; {n('error')} "
        f"returned an unusable result; {n('missing')} returned nothing.** Each unit is one row "
        "of `points.csv` with its status; none is dropped.", "",
        *condition_table(rows, fleet), "",
    ]
    if n("missing") or n("error"):
        md += ["**This is a subset of the requested grid.** The bounds below are worst values "
               "over the returned units only and say nothing about the units without a result; "
               "the tables count those under \"no result\". A later record supersedes this one "
               "when the remaining units run.", ""]
    if refusals:
        md += [f"The batch fleet refused a launch for lack of shared capacity {refusals} times "
               f"during submission (`batch_no_capacity`); `klt sim --wait-for-capacity 600` "
               f"waited and retried. First refusal: `{refusal_text}`. No grid unit was run on "
               f"the submitting host.", ""]
    if stale:
        md += [f"**{len(stale)} returned units were run from a deck that this revision no longer "
               f"composes** (deck hash differs), for example `{stale[0]}`.", ""]
    elif n("missing") < total:
        md += ["Every returned unit's deck hash equals the deck this revision composes.", ""]

    md += ["## Results against the proposed section 3 targets", "",
           "Targets are the **proposed** values in `spec/target-spec.md` section 3; none is "
           "ratified and none was changed for this record. Figures are the worst over all four "
           "lanes and all returned units. \"Conservative\" repeats an E1 figure from the extreme "
           "of each bit's central-20 % window instead of its mean (see Method). A unit is "
           "`marginal` when the mean meets a bound and the window extreme does not. The zero-load "
           "runs grade only the E2 lower bound, as section 2.3 declares.", ""]
    for rate in bench.RATES_MHZ:
        ui = 1.0 / (rate * 1e7)
        md += [f"### {rate:g} MHz pixel rate ({rate * 10:g} Mb/s, UI {ui * 1e12:.1f} ps)", "",
               "| Bound | Proposed target | C_load | Worst observed (unit) | Conservative | met | "
               "marginal | missed | no result |", "|---|---|---|---|---|---|---|---|---|",
               *bound_rows(rows, rate), ""]
    breakdown = missed_breakdown(rows)
    md += ["### Missed and marginal bounds", ""]
    if breakdown:
        md += [f"{any_missed} returned units miss at least one bound and {any_marginal} more are "
               "marginal on at least one. They are recorded as such; no target or device size "
               "was changed after these runs.", "", *breakdown, ""]
    elif ok_rows(rows):
        md += ["No returned unit misses a graded bound and none is marginal.", ""]
    else:
        md += ["No unit returned, so nothing is graded.", ""]

    md += ["## NOM (tt, 27 °C, 1.20 V, 3.300 V, nominal bias, 50 % duty)", "",
           "Single units run through `klt sim` on the submitting host.", "",
           *nominal_table(nominal), "",
           "## Power at the section 5 boundary", "", *power_section(nominal, rows), "",
           "**Blocks inside the section 5 boundary that this bench does not contain**: the three "
           "TMDS encoders, the RTL serializer (`rtl/tmds_serializer.v`, everything before the "
           "final 2:1 stage), and the block's clock distribution. Their `VDD1V2` power is not "
           "in the figures above, so P1 is not demonstrated by this record. The bandgap is "
           "outside the boundary; `VREF` drives a gate and sources no current into the block.", "",
           "## Device voltages seen in these functional runs", "",
           "These monitors cover the devices nearest the pads during normal switching. They are "
           "**not** the section 4.3 cases (N with its own stimulus set, O, H1 to H4) and settle "
           "no S row. The LV figures are node voltages to ground, which bound each LV terminal "
           "pair only as far as the other terminal stays at or above ground; the minimum rows "
           "show how far below ground these nodes go.", "", *stress_section(rows), "",
           "**S4 is open, not passed.** Each pad is the drain of an `sg13_hv_nmos` whose bulk is "
           "the grounded substrate, so its drain junction is reverse-biased by the pad voltage: "
           "the point's `AVCC` at the high level, 3.465 V at the top of G135. That is above the 1.6 V "
           "value in S4, and the spec holds S4 open for any HV junction above 1.6 V until a "
           "decision record cites a qualified limit.", "",
           "## Method", "",
           "- **Settled level.** E1 defines the level as the median of the central 20 % of the "
           "bit. The decks report that window's time average, minimum and maximum; the graded "
           "figure is the average."]
    if checks:
        md.append("  The waveform reference (`reference.py`, true median and interpolated "
                  "crossings from the saved pad waveforms) differs from the in-deck figures by at "
                  "most " + "; ".join(f"{c['level_v'] * 1e3:.3f} mV and {c['time_s'] * 1e12:.2f} ps "
                                      f"(`{c['unit']}`)" for c in checks) + ".")
    else:
        md.append("  No NOM waveform was available when this record was written, so the average "
                  "was not compared with the true median here.")
    window = extreme(rows, ("level_window_v",), max)
    spread = extreme(rows, ("threshold_ref_spread_v",), max)
    md += [
        f"  The largest movement of a pad inside one graded window is {fmt(window, 1e3, 2, 'mV')}: "
        "the levels are still settling inside the measurement window at the worst unit, which "
        "is what the conservative column bounds." if window else
        "  No grid unit returned, so the in-window movement over G135 is not known.",
        "- **Edges.** 20 % and 80 % thresholds of each lane's differential voltage are taken "
        "between its own plateau levels (bits at least third in a run, in the level-reference "
        "sequence). E2(b) uses the same reference levels for the PRBS edges."
        + (f" The graded bits' settled levels differ from those reference levels by at most "
           f"{fmt(spread, 1e3, 2, 'mV')}." if spread else ""),
        "- **Skew.** E3 is the time between each pad's crossing of its own mid level at every "
        "PRBS (or clock-character) transition. At schematic level the two legs have identical "
        "wiring, so this is the circuit's own asymmetry only.",
        f"- **Solver.** Transient with a largest step of UI/{round(1 / bench.TMAX_UI_FRACTION)}; "
        "PSP103 through OSDI, `mos_<corner>` sections of `cornerMOSlv.lib` and "
        "`cornerMOShv.lib`. The step was chosen from a one-off NOM comparison with a 10 ps "
        "run during bench development (edge times within 4 ps, levels within 0.27 mV); that "
        "comparison's files were not kept and it is not evidence.",
        "- **Stimulus assumptions.** `clk_half` edges 100 ps; half-rate data changes 400 ps "
        "after the rising `clk_half` edge with 100 ps edges. These stand in for the RTL "
        "serializer's flops and are not yet tied to extracted digital timing.", "",
        "## What this record does not show", "",
        "- Anything on an extracted layout. Routed intra-pair skew (the layout part of E3), E4, "
        "E5, S5 (i) conductor currents, and every row's final section 6 evidence need the "
        "extracted macro.",
        "- Mismatch (section 2.3): no Monte Carlo was run. Section 2.3's statistical rule is "
        "untested for every row here.",
        "- The section 4.3 cases N, O and H1 to H4, including the unpowered-core case with "
        "`AVCC` present. Protection of the pad devices in that state is designed for (the "
        "cascode gate network is powered from `AVCC`) but **not verified**.",
        "- Stability and start-up of the bias loop. Every run starts from a DC operating point.",
        "- Eye opening: E1 to E3 and duty only, as the issue scopes it.",
        "- ESD devices, pad and package parasitics, supply impedance.", "",
        "## Reproduce", "",
        "```sh",
        "python3 -m unittest -v verification.test_tx_drv",
        "python3 sim/tx-drv/run.py plan",
        "python3 sim/tx-drv/run.py nominal       # five single units, local",
        "python3 sim/tx-drv/run.py submit        # 16 requests to the batch fleet",
        "python3 sim/tx-drv/run.py collect",
        "python3 sim/tx-drv/record.py",
        "```", "",
        "## Environment", "",
        f"- `klt` {', '.join(klts) or 'unknown'}; ngspice {', '.join(engines) or 'unknown'} "
        "(as reported by the returned `klt sim` reports).",
        f"- Fleet runner `klt` {', '.join(runners) or 'unknown (no fleet report returned)'}.",
        "- PDK: IHP SG13G2 through `klt`'s `ihp-sg13g2` variant. "
        + (f"{listed} of {len(reports)} returned reports list the model files their host resolved, "
           f"with SHA-256 (`fleet.json`, `model_file_sets`): {len(model_sets)} distinct set"
           + ("" if len(model_sets) == 1 else "s — **hosts differed**") + ". "
           if model_sets else "No returned report lists per-file model hashes. ")
        + (f"The other {len(reports) - listed} reports (the fleet's) carry no per-file hashes; "
           "their models are identified only by the worker's PDK stamp "
           + "; ".join(f"`{json.loads(x)[0]}` (install SHA-256 `{json.loads(x)[1]}`)" for x in stamps)
           + ". " if len(reports) > listed and stamps else "")
        + ("".join(f"Cross-check: unit `{c['unit']}` was also run on the submitting host from the "
                   f"byte-identical deck; {c['identical']} of {c['figures']} reduced figures are "
                   f"identical to the fleet's"
                   + ("" if c["identical"] == c["figures"] else
                      f" (largest relative difference {c['largest_relative_difference']:.2e})") + ". "
                   for c in cross) if cross else
           "No grid unit was re-run on the submitting host to cross-check the fleet's models."),
        f"- Files in `{record_id}/`: `points.csv`, `nominal.csv`, `fleet.json`. Per-unit "
        "simulator output is not committed; `points.csv` carries each unit's deck and stdout "
        "SHA-256.", "",
    ]
    record_dir.mkdir(parents=True)
    shutil.copyfile(work / "points.csv", record_dir / "points.csv")
    shutil.copyfile(work / "nominal.csv", record_dir / "nominal.csv")
    (record_dir / "fleet.json").write_text(json.dumps(
        {"grid": fleet, "nominal": nominal_fleet, "capacity_refusals": refusals,
         "reference_checks": checks, "fleet_crosschecks": cross},
        indent=1, sort_keys=True) + "\n")
    record_md.write_text("\n".join(md))
    return record_md


_POINTS: dict[str, bench.Point] = {}


def _point(row: dict) -> bench.Point:
    """The bench point a table row stands for, found by its unit id."""
    if not _POINTS:
        _POINTS.update({p.unit_id: p for p in run.grid_points() + run.nominal_points()})
    return _POINTS[row["unit"]]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, default=HERE / "_build" / "g135")
    parser.add_argument("--out", type=Path, default=HERE / "records")
    args = parser.parse_args()
    path = write_record(args.work.resolve(), dt.datetime.now(dt.timezone.utc), args.out.resolve())
    print(path.relative_to(REPO) if path.is_relative_to(REPO) else path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
