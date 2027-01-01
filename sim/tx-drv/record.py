"""Write the committed record of one tx-drv bench run.

    python3 sim/tx-drv/record.py [--work sim/tx-drv/_build/g135]

Revalidates and remeasures each returned unit, ignoring scratch CSVs, then writes

    sim/tx-drv/records/<record-id>.md          the record
    sim/tx-drv/records/<record-id>/points.csv  one row per requested G135 unit
    sim/tx-drv/records/<record-id>/nominal.csv the NOM runs
    sim/tx-drv/records/<record-id>/crosschecks.csv  individual local checks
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
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))

import bench
import reduce
import reference
import run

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


def section_2_3_bounds() -> list[tuple]:
    """The 39 bounds of spec section 2.3: label, rate, loaded, column, sign, limit, scale, unit.

    Sign is +1 for a lower limit and -1 for an upper one, so the margin is
    `sign * (value - limit)` and a negative margin is a miss.
    """
    bounds = []
    for rate in bench.RATES_MHZ:
        ui = 1.0 / (rate * 1e7)
        for name, stem, key in (("E1 low, `AVCC − V_low`", "e1_low_drop", "e1_low_drop_v"),
                                ("E1 high, `V_high − AVCC`", "e1_high_err", "e1_high_err_v"),
                                ("E1 differential", "e1_diff_pp", "e1_diff_pp_v")):
            for end, sign, limit in (("min", 1, T[key][0]), ("max", -1, T[key][1])):
                bounds.append((name, rate, True, f"{stem}_{end}_v", sign, limit, 1e3, "mV"))
        for group in "ab":
            for edge in ("tr", "tf"):
                name, column = f"E2({group}) `t_{edge[1]}`", f"e2{group}_{edge}"
                bounds += [(name, rate, True, f"{column}_max_s", -1, T["e2_max_ui"] * ui, 1e12, "ps"),
                           (name, rate, True, f"{column}_min_s", 1, T["e2_min_s"], 1e12, "ps"),
                           (name, rate, False, f"{column}_min_s", 1, T["e2_min_s"], 1e12, "ps")]
        bounds.append(("E3 skew (UI limit)", rate, True, "e3_skew_max_s", -1, T["e3_max_ui"] * ui, 1e12, "ps"))
        if rate == 74.25:
            bounds.append(("E3 skew (200 ps limit)", rate, True, "e3_skew_max_s", -1, T["e3_max_s_74"], 1e12, "ps"))
    return bounds


def margin_table(rows: list[dict], local: list[dict] | None = None) -> list[str]:
    """The returned unit with the smallest margin for each section 2.3 bound."""
    fine = [r for r in local or [] if r.get("max_step_ps")]
    partners = run.zero_load_duty_partners()
    lines = [("| Bound | Rate (MHz) | C_load | Limit | UI/32 value | Margin | Limiting unit | Returned | "
              "Finer step (edge, margin) |"),
             "|---|---|---|---|---|---|---|---|---|"]
    for name, rate, loaded, column, sign, limit, scale, unit in section_2_3_bounds():
        members = select(rows, rate, loaded)
        good = ok_rows(members)
        head = (f"| {name} | {rate:g} | {'1.5 pF' if loaded else '0'} | "
                f"{'≥' if sign > 0 else '≤'} {limit * scale:.5g} {unit} | ")
        tail = f"{len(good)} of {len(members)} |"
        if not good:
            lines.append(f"{head}no result | — | — | {tail} — |")
            continue
        worst = run.limiting_row(good, column, sign)
        seen = value(worst, column)
        # Match both the physical unit and this bound's phase and direction.
        refined = []
        if not loaded:
            other = partners.get(worst["unit"])
            matches = {r["max_step_ps"]: r for r in fine if r["unit"] == worst["unit"]}
            steps = {r["max_step_ps"] for r in fine if r["unit"] in (worst["unit"], other)}
            for step in sorted(steps, key=float, reverse=True):
                if step not in matches:
                    refined.append(f"{step} ps **unchecked** for `{worst['unit']}`")
                    continue
                check = matches[step]
                if check["status"] != "ok":
                    refined.append(f"{step} ps (**{check['status']}**, no grade) **unchecked**")
                    continue
                edge = value(check, column)
                margin = (edge - limit) * scale
                refined.append(f"{step} ps ({edge * scale:.2f} ps, "
                               f"{margin:+.2f} ps{' **missed**' if margin < 0 else ''})")
                # UI/32 picks the unit to recheck, but another unit can be faster at this step.
                peers = [r for r in ok_rows(select(fine, rate, loaded)) if r["max_step_ps"] == step]
                if other and not any(r["unit"] == other for r in peers):
                    refined.append(f"{step} ps **unchecked** for `{other}`")
                fastest = run.limiting_row(peers, column, sign)
                if value(fastest, column) < edge:
                    edge = value(fastest, column)
                    margin = (edge - limit) * scale
                    refined.append(f"**limiting unit changed** at {step} ps to "
                                   f"`{fastest['unit']}` ({edge * scale:.2f} ps, "
                                   f"{margin:+.2f} ps{' **missed**' if margin < 0 else ''})")
            if not steps:
                refined.append("**unchecked**")
        detail = "<br>".join(refined) or "—"
        lines.append(f"{head}{seen * scale:.2f} {unit} | {sign * (seen - limit) * scale:.2f} {unit} | "
                     f"`{worst['unit']}` | {tail} {detail} |")
    return lines


def step_table(local: list[dict]) -> list[str]:
    """Fastest edge of each local zero-load run, including its UI/32 control."""
    units = {r["unit"] for r in local if r.get("max_step_ps")}
    if not units:
        return []
    lines = ["### Zero-load solver checks", "",
             ("Each row takes the fastest 20–80 % edge across both phases and directions. "
              f"The margin is relative to the proposed {T['e2_min_s'] * 1e12:g} ps lower bound. "
              "The fastest phase or direction can change with the step."), "",
             "| Unit | Maximum step | Fastest edge | Time | Margin | Missed |",
             "|---|---|---|---|---|---|"]
    for row in local:
        if row["unit"] not in units:
            continue
        step = f"{row['max_step_ps']} ps" if row.get("max_step_ps") else "UI/32"
        head = f"| `{row['unit']}` | {step} |"
        if row["status"] != "ok":
            lines.append(f"{head} {row['status']} | — | — | — |")
            continue
        edge, label = run.fastest_edge(row)
        lines.append(f"{head} {label} | {edge * 1e12:.2f} ps | "
                     f"{(edge - T['e2_min_s']) * 1e12:+.2f} ps | {row['missed'] or 'none'} |")
    return lines + [""]


def missed_breakdown(rows: list[dict]) -> list[str]:
    """Every (bound, rate, load) with a missed or marginal unit, by corner."""
    lines = []
    for state in ("missed", "marginal"):
        groups: dict[tuple, list[dict]] = {}
        for row in ok_rows(rows):
            for key in row.get(state, "").split():
                groups.setdefault((key, row["rate_mhz"], row["c_load_pf"]), []).append(row)
        for (key, rate, load), members in sorted(groups.items()):
            def by(col, rows=members):
                counts = Counter(m[col] for m in rows)
                return ", ".join(f"{name} {counts[name]}" for name in sorted(counts, key=str))

            lines.append(
                f"- **{key} {state}** at {rate} MHz, {float(load):g} pF: {len(members)} units. "
                f"Process: {by('process')}. Temperature (°C): {by('temp_c')}. "
                f"VDD1V2 (V): {by('vdd1v2')}. AVCC (V): {by('avcc')}. "
                f"Bias: {by('bias')}. Duty: {by('duty')}.")
    return lines


def condition_table(rows: list[dict], fleet: dict) -> list[str]:
    lines = [("| Request | Rate (MHz) | C_load (pF) | Bias | Duty | Requested | ok | error | missing | "
             "Units with a missed bound | Fleet job | Job result |"),
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    by_cond: dict[str, list[dict]] = {}
    for row in rows:
        by_cond.setdefault(row["request"], []).append(row)
    for cond, members in by_cond.items():
        n = Counter(m["status"] for m in members)
        job = fleet.get(cond, {})
        first = members[0]
        lines.append(
            f"| `{cond}` | {first['rate_mhz']} | {float(first['c_load_pf']):g} | {first['bias']} | "
            f"{first['duty']} | {len(members)} | {n['ok']} | {n['error']} | {n['missing']} | "
            f"{sum(1 for m in members if m.get('missed'))} | {job.get('job_id') or '—'} | "
            f"{job.get('status') or 'no report returned'} |")
    return lines


def fleet_summary(chosen: dict[str, run.Attempt], conds: list[str]) -> dict:
    """What `klt sim` reported for each request: job, counts, versions, model files."""
    out = {}
    for cond in conds:
        if cond not in chosen or not isinstance(chosen[cond].report.get("units"), list):
            continue
        report = chosen[cond].report
        env = run.mapping(report.get("environment"))
        remote = run.mapping(env.get("remote"))
        hashes = {}
        for unit in report["units"]:
            files = run.mapping(run.mapping(run.mapping(unit).get("host_resolved_files")).get("sha256"))
            digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
            hashes.setdefault(digest, {"units": 0, "files": files})["units"] += 1
        out[cond] = {
            "attempt": chosen[cond].path.name,
            "status": report.get("status"), "backend": report.get("backend"),
            "unit_count": report.get("unit_count"), "passed": report.get("passed"),
            "errored": report.get("errored"), "timed_out": report.get("timed_out"),
            "job_id": remote.get("job_id"),
            "engine_version": env.get("engine_version"), "klt_version": env.get("klt_version"),
            "ngspice_init": env.get("ngspice_init"),
            "remote": _remote(remote),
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
    worker = run.mapping(remote.get("worker_environment"))
    simulator = run.mapping(worker.get("simulator"))
    pdk = run.mapping(worker.get("pdk"))
    out["worker"] = {
        "pdk": {**pdk, "install": run.mapping(pdk.get("install"))} if pdk else None, "cpu_model": worker.get("cpu_model"),
        "simulator_sha256": simulator.get("binary_sha256"), "ngspice_init": worker.get("ngspice_init"),
        "simulator_banner": str(simulator.get("version_banner") or "").strip().splitlines()[1:2],
        "pdk_stamp_comparison": worker.get("pdk_stamp_comparison"),
    }
    return out


def crosschecks(rows: list[dict], local: list[dict]) -> list[dict]:
    """Compare verified measurements where both executions are available."""
    grid = {r["unit"]: r for r in ok_rows(rows)}
    checks = []
    for a in ok_rows(local):
        b = grid.get(a["unit"])
        if not b or a["deck_sha256"] != b["deck_sha256"]:
            continue
        numeric = [k for k in a if k.endswith(("_s", "_v", "_w", "_a")) or k.startswith("r2_")]
        checks.append({"unit": a["unit"], "figures": len(numeric),
                       "identical": sum(a[k] == b[k] for k in numeric),
                       "largest_relative_difference": max(
                           abs(a[k] - b[k]) / max(abs(a[k]), abs(b[k]), 1e-30) for k in numeric)})
    return checks


def reference_checks(work: Path, chosen: dict[str, run.Attempt], local: list[dict]) -> list[dict]:
    """Independently check the NOM and individual corner measurements."""
    checks = []
    points = {p.unit_id: p for p in run.grid_points() + run.nominal_points()}
    for row in ok_rows(local):
        point = replace(points[row["unit"]], max_step_ps=row.get("max_step_ps"))
        provenance, raw, text = run.verified_outputs(
            work, point, row["request"], chosen[row["request"]])
        if any(row[k] != v for k, v in provenance.items()):
            raise SystemExit(f"{point.unit_id} changed while recording")
        reduced = reduce.reduce_run(point, text, raw)
        checks.append({"unit": point.unit_id, "request": row["request"],
                       **reference.compare(point, reduced, raw)})
    return checks


def capacity_refusals(work: Path) -> tuple[int, str]:
    total, sample = 0, ""
    for log in sorted(work.glob("submit/*/klt.log")):
        for line in log.read_text(errors="replace").splitlines():
            if "batch_no_capacity" in line:
                total += 1
                sample = sample or line.split(" -- ", 1)[-1][:236].rsplit(" ", 1)[0] + " …"
    return total, sample


def git(*argv: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *argv], capture_output=True,
                          text=True, check=True).stdout.strip()


def nominal_table(nominal: list[dict]) -> list[str]:
    head = [("| Run | E1 low (mV) | E1 high (mV) | Differential (mV) | Edges (a) (ps) | Edges (b) (ps) | "
            "Skew (ps) | Duty (%) | Missed | Marginal |"), "|---|---|---|---|---|---|---|---|---|---|"]
    for row in nominal:
        if row["status"] != "ok":
            head.append(f"| `{row['unit']}` | {row['status']}: {row['note']} | | | | | | | | |")
            continue
        def v(key, scale, row=row):
            return value(row, key) * scale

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
    long_runs = [r for r in ok_rows(nominal) if (value(r, "averaged_bits") or 0) >= 1270]
    if long_runs:
        r = long_runs[0]
        def mw(key):
            return value(r, key) * 1e3

        total = mw("p_total_w")
        verdict = "met" if total <= T["p1_max_w"] * 1e3 else "**missed**"
        lines += [
            (f"NOM, 742.5 Mb/s, 1.5 pF, run `{r['unit']}`, averaged over "
            f"{int(float(r['averaged_bits']))} bits (127 characters, the section 5 window)."),
            "",
            "| Quantity | Value (mW) |", "|---|---|",
            f"| `P_VDD1V2` (1.20 V × current into the `vdd` pin) | {mw('p_vdd1v2_w'):.3f} |",
            f"| `P_AVCC` (3.300 V × all current drawn from the AVCC source) | {mw('p_avcc_w'):.3f} |",
            f"| External termination power (part of `P_AVCC`) | {mw('p_termination_w'):.3f} |",
            f"| On-die power, `P` minus termination power | {mw('p_on_die_w'):.3f} |",
            f"| of which dissipated in the external `REXT` | {mw('p_rext_external_w'):.3f} |",
            f"| **`P = P_VDD1V2 + P_AVCC`** | **{total:.3f}** |",
            "",
            (f"Against the proposed P1 target of {T['p1_max_w'] * 1e3:g} mW this is {verdict} "
            f"for the blocks in the bench only. The AVCC supply pin (bias cell) draws "
            f"{value(r, 'i_avcc_pin_a') * 1e3:.3f} mA of the `P_AVCC` current."),
        ]
    else:
        lines.append("The 127-character NOM power run returned no result, so this record has no "
                     "figure to set against P1.")
    loaded = [r for r in ok_rows(rows) if float(r["c_load_pf"]) > 0]
    if loaded:
        if any((value(r, "averaged_bits") or 0) < 1270 for r in loaded):
            raise ValueError("loaded grid power requires at least 127 characters")
        lines += ["", ("Returned loaded G135 units over 127 characters at each rail’s own "
                  "voltage. P1 binds only at NOM."), "",
                  "| Quantity | Minimum | Maximum |", "|---|---|---|"]
        for key in ("p_vdd1v2_w", "p_avcc_w", "p_termination_w", "p_on_die_w", "p_total_w"):
            lines.append(f"| `{key}` | {fmt(extreme(loaded, (key,), min), 1e3, 3, 'mW')} | "
                         f"{fmt(extreme(loaded, (key,), max), 1e3, 3, 'mW')} |")
    else:
        lines += ["", "No loaded fleet result is available for the G135 power report."]
    return lines


def stress_section(rows: list[dict]) -> list[str]:
    good = ok_rows(rows)
    if not good:
        return ["No verified device voltages are available."]
    items = [
        ("Pad cascode (`sg13_hv_nmos`, L = 0.45 µm) `V_DS`, maximum", ("casc_vds_v",), max, "S2 3.0 V"),
        ("Pad cascode `V_GD` (pad above gate), maximum", ("casc_vgd_v",), max, "S2 3.0 V"),
        ("Cascode source = LV switch drain to ground, maximum", ("mid_max_v",), max, "S3 1.6 V"),
        ("Cascode source to ground, minimum", ("mid_min_v",), min, "—"),
        ("LV switch gate to ground, maximum", ("gate_max_v",), max, "S3 1.6 V / 1.65 V at 125 °C"),
        ("LV switch gate to ground, minimum", ("gate_min_v",), min, "—"),
        ("Tail node to ground, maximum", ("tail_max_v",), max, "S3 1.6 V"),
    ]
    peak = max(good, key=lambda r: float(r["pad_max_v"]))
    step = f"{peak['max_step_ps']} ps" if peak.get("max_step_ps") else "UI/32"
    lines = ["| Monitor | Worst over returned units | Proposed section 4.2 value it relates to |",
             "|---|---|---|",
             f"| Pad drain to grounded bulk, highest sample over the full trace | "
             f"{float(peak['pad_max_v']):.5f} V (`{peak['unit']}`, {step}) | S4 open |"]
    for label, keys, pick, limit in items:
        lines.append(f"| {label} | {fmt(extreme(good, keys, pick), 1, 3, 'V')} | {limit} |")
    return lines


def write_record(work: Path, when: dt.datetime, out_root: Path,
                 supersedes: str | None = None, note: str = "", workers: int = 1) -> Path:
    if supersedes and (not RECORD_ID_RE.fullmatch(supersedes)
                       or not (out_root / f"{supersedes}.md").is_file()):
        raise SystemExit("supersedes must name an existing record")
    manifest = run.checked_manifest(work, run.grid_requests())
    netlist_sha = manifest["dut_netlist_sha256"]
    if git("status", "--porcelain", "--", "design", str(run.MODEL_PINS_PATH.relative_to(run.REPO)),
           str(bench.SPINIT.relative_to(run.REPO)),
           "sim/tx-drv/bench.py", "sim/tx-drv/reduce.py",
           "sim/tx-drv/run.py", "sim/tx-drv/reference.py", "sim/tx-drv/waveform.py", "sim/tx-drv/record.py"):
        raise SystemExit("design or bench has uncommitted changes; commit before recording")
    sha = git("rev-parse", "HEAD")
    record_id = f"{when.strftime('%Y%m%d-%H%M%S')}-{sha[:7]}"
    assert RECORD_ID_RE.match(record_id)
    record_md, record_dir = out_root / f"{record_id}.md", out_root / record_id
    if record_md.exists() or record_dir.exists():
        raise SystemExit(f"record {record_id} exists; records are append-only")
    # One selection of immutable attempts supplies every row, summary and check.
    chosen = run.attempts(work)
    tables = run.collect(work, chosen, workers)
    rows, nominal, local = tables["points"], tables["nominal"], tables["crosschecks"]
    fleet = fleet_summary(chosen, manifest["requests"])
    checks = reference_checks(work, chosen, nominal + local)
    cross = crosschecks(rows, local)
    refusals, refusal_text = capacity_refusals(work)

    total = len(rows)
    n = Counter(r["status"] for r in rows)
    any_missed = sum(1 for r in ok_rows(rows) if r.get("missed"))
    any_marginal = sum(1 for r in ok_rows(rows) if r.get("marginal") and not r.get("missed"))
    nominal_fleet = fleet_summary(chosen, [f"nom_{p.unit_id}" for p in run.nominal_points()])
    local_reports = fleet_summary(chosen, [row["request"] for row in local])
    reports = list(fleet.values()) + list(nominal_fleet.values()) + list(local_reports.values())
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
        ("Schematic-level characterization for issue #3, part 1. **This record ratifies no "
        "spec row.** Mismatch and the section 4.3 SOA cases remain open."), "",
        (f"Generated {when.isoformat(timespec='seconds')} at revision `{sha}`. "
        f"The `klt netlist` export of `design/tmds_tx_drv.sch` is "
        f"`design/netlist/{bench.DUT_NETLIST}` (SHA-256 `{netlist_sha}`)."), "",
        *([f"**Supersedes [{supersedes}]({supersedes}.md).**", ""] if supersedes else []),
        *([note, ""] if note else []),
        "## Coverage", "",
        (f"**{n['ok']} of {total} planned fleet units returned a verified result.** "
        f"{n['error']} returned unusable data and {n['missing']} returned nothing. "
        "Each planned unit has one row in `points.csv`."), "",
        (f"The {len(manifest['requests'])} requests cover the 135 process, temperature and supply "
        "combinations of G135, both rates (74.25 and 25 MHz), both loads (1.5 pF and 0) "
        "and all four combinations of bias and clock duty extremes. Bias lo pairs "
        "`VREF` −1.5 % with `REXT` +1 %. Bias hi reverses both signs. Nominal values are "
        "1.050 V and 4.2 kΩ. Duty extremes are 47 % and 53 %."), "",
        *(condition_table(rows, fleet) + [""] if fleet else []),
    ]
    if n["missing"] or n["error"]:
        md += [("**Grid coverage is incomplete.** Missing and unusable units have no grade. "
               "The local checks below cannot establish the worst G135 margins."), ""]
    if refusals:
        md += [(f"The batch fleet refused a launch for lack of shared capacity {refusals} times "
               f"during submission (`batch_no_capacity`); `klt sim --wait-for-capacity 600` "
               f"waited and retried. First refusal: `{refusal_text}`."), ""]
    md += [("Every graded row requires a passing klt unit and matching report, deck, "
           "included netlist and hashes for both measured outputs. The report and the unit’s own "
           "completion record must agree on outputs and models. A request is answered only by the "
           "job saved for it. Failed checks are errors."), ""]

    md += ["## Proposed section 3 targets", "",
           ("Each figure covers all four lanes. The zero-load runs grade only the E2 lower bound. "
           "A marginal result means the E1 median meets its bound but a window extreme crosses it. "
           "The conservative figures use the window extremes."), ""]
    if ok_rows(rows):
        for rate in bench.RATES_MHZ:
            ui = 1.0 / (rate * 1e7)
            md += [f"### Fleet at {rate:g} MHz ({rate * 10:g} Mb/s, UI {ui * 1e12:.1f} ps)", "",
                   ("| Bound | Proposed target | C_load | Worst observed (unit) | Conservative | met | "
                   "marginal | missed | no result |"), "|---|---|---|---|---|---|---|---|---|",
                   *bound_rows(rows, rate), ""]
        md += ["### Missed and marginal bounds", "",
               (f"{any_missed} verified fleet units miss at least one bound and {any_marginal} more "
               "are marginal on at least one."), "", *missed_breakdown(rows), "",
               "### Section 2.3 margins", "",
               ("For each of the 39 statistical bounds, this is the verified fleet unit with the "
               "smallest margin over both bias and both duty extremes. A negative margin is a miss. "
               + ("" if n["ok"] == total else
                  "**Coverage is incomplete, so a limiting unit is provisional wherever fewer units "
                  "returned than were planned.** ")
               + "The final column gives local checks of the same bound at the fleet's limiting "
               "unit. UI/32 can overstate the margin, and another checked unit can be faster at "
               "the same finer step. Those rows say **limiting unit changed**. A check at "
               "only one clock duty leaves the other duty **unchecked** at that step. "
               "Recheck both duties before selecting Monte Carlo corners."), "",
               *margin_table(rows, local), ""]
    else:
        md += ["No verified fleet result. No G135 bound can be assessed.", ""]

    md += ["## NOM (tt, 27 °C, 1.20 V, 3.300 V, nominal bias, 50 % duty)", "",
           "Single units run through `klt sim` on the submitting host.", "",
           *nominal_table(nominal), ""]
    if local:
        md += ["## Individual corner checks", "",
               ("These local runs are separate from fleet coverage. See `crosschecks.csv` "
               "for per-direction edges, rail power and hashes."), "", *step_table(local)]
        controls = [r for r in local if not r.get("max_step_ps")]
        if controls:
            md += ["### Local runs at UI/32", "", *nominal_table(controls), ""]
        for row in ok_rows(local):
            if row.get("averaged_bits"):
                md += [(f"At `{row['unit']}`, power over {row['averaged_bits']} bits was "
                       f"{row['p_vdd1v2_w'] * 1e3:.3f} mW on VDD1V2 and {row['p_avcc_w'] * 1e3:.3f} mW "
                       f"on AVCC, totaling {row['p_total_w'] * 1e3:.3f} mW. Terminations accounted for "
                       f"{row['p_termination_w'] * 1e3:.3f} mW, leaving {row['p_on_die_w'] * 1e3:.3f} mW "
                       "on die under section 5."), ""]
    md += ["## Power at the section 5 boundary", "", *power_section(nominal, rows), "",
           ("**P1 remains unverified.** The bench excludes the three TMDS encoders, the RTL "
           "serializer before the final 2:1 stage and the block’s clock distribution. These "
           "contribute to `P_VDD1V2` in the complete transmitter. The external bandgap is "
           "outside the boundary. `VREF` drives a gate."), "",
           "## Device voltages seen in these functional runs", "",
           ("These monitors cover the devices nearest the pads during normal switching in the "
           "verified local and fleet runs. They settle no S row. The LV figures are node voltages "
           "to ground. They bound each LV terminal pair only while the other terminal stays at "
           "or above ground."), "", *stress_section(rows + nominal + local), "",
           ("**S4 remains open.** Each pad is the drain of an `sg13_hv_nmos` with grounded bulk. "
           "The maximum G135 AVCC setting is 3.465 V. Switching overshoot can raise the pad "
           "voltage and drain junction reverse bias above AVCC. S4 stays open for HV junction "
           "bias above 1.6 V until a decision record cites a qualified limit."), "",
           "## Method", "",
           ("Each lane contains the final 2:1 serializer stage, pre-driver, LV steering pair "
           "and open-drain HV cascodes. The lanes share a bias cell. Each pad has a 50 Ω "
           "termination to AVCC. A 50-bit reference sequence precedes PRBS7 with lane offsets "
           "0, 41 and 83. The clock lane repeats five low bits and five high bits throughout. "
           "Loaded grid runs and the NOM power run use ten PRBS periods. Short runs use one."), "",
           ("- **Settled level.** For each PRBS bit following two equal bits, E1 uses "
           "the time medians of both pads and their difference over the central 20 % of the bit. "
           "The reducer integrates duration below each voltage on the piecewise-linear waveform. "
           "The worst bit counts.")]
    if checks:
        md.append("- **Independent check.** A second implementation samples each window uniformly "
                  "at 201 points. Across the local runs its largest differences from the continuous "
                  f"calculation were {max(c['level_v'] for c in checks) * 1e6:.4g} µV for E1, "
                  f"{max(c['e2a_s'] for c in checks) * 1e15:.4g} fs for E2(a) and "
                  f"{max(c['e2b_s'] for c in checks) * 1e15:.4g} fs for E2(b). "
                  "The comparison matches lane, direction and minimum or maximum separately.")
    md += [
        ("- **Edges.** Each lane uses its own 20 % and 80 % differential thresholds. "
        "For E2(a), average each polarity’s medians from the third and later bits of each "
        "reference plateau. For E2(b), average each polarity’s qualifying PRBS medians. "
        "The clock follows the same split. Bit 50 opens the PRBS interval."),
        ("- **Skew.** E3 is the time between each pad's crossing of its own mid level at every "
        "transition in the PRBS interval, including the clock. The two legs have identical "
        "wiring, so this is the circuit's own asymmetry only."),
        (f"- **Solver.** The grid and NOM maximum step is UI/{round(1 / bench.TMAX_UI_FRACTION)}. "
        "Between the local decks for one unit only the maximum transient step changes. "
        "Local runs use a copy of the harness system `spinit` and verify both that file and "
        "the generated `.spiceinit`. Both backends require empty auxiliary input maps and "
        f"klt's generated lines (`{'; '.join(run.SOLVER_INIT)}`). "
        "Fleet workers do not attest their system `spinit`. Comparisons with fleet results "
        "use matching decks but cannot establish identical startup settings across hosts. "
        "PSP103 through OSDI, `mos_<corner>` sections of `cornerMOSlv.lib` and "
        "`cornerMOShv.lib`."),
        ("- **Stimulus assumptions.** `clk_half` has 100 ps edges. Half-rate data changes 400 ps "
        "after the rising `clk_half` edge with 100 ps edges. These stand in for the RTL "
        "serializer's flops and are not yet tied to extracted digital timing."), "",
        "## What this record does not show", "",
        ("- Anything on an extracted layout. Routed intra-pair skew (the layout part of E3), E4, "
        "E5, S5 (i) conductor currents, and every row's final section 6 evidence need the "
        "extracted macro."),
        "- Mismatch and the section 2.3 statistical rule still require Monte Carlo runs.",
        ("- The section 4.3 cases N, O and H1 to H4, including the unpowered-core case with "
        "`AVCC` present. Protection of the pad devices in that state is designed for (the "
        "cascode gate network is powered from `AVCC`) but **not verified**."),
        "- Stability and start-up of the bias loop. Every run starts from a DC operating point.",
        "- Eye opening remains outside the scope of this bench.",
        "- ESD devices, pad and package parasitics, supply impedance.", "",
        "## Reproduce", "",
        "```sh",
        "python3 -m unittest -v verification.test_tx_drv",
        "python3 sim/tx-drv/run.py plan",
        "python3 sim/tx-drv/run.py nominal       # five single units, local",
        *(f"python3 sim/tx-drv/run.py crosscheck {r['unit']}"
          + (f" --max-step-ps {r['max_step_ps']}" if r.get("max_step_ps") else "") for r in local),
        "python3 sim/tx-drv/run.py submit        # launch on the batch fleet",
        "python3 sim/tx-drv/run.py fetch         # wait for the jobs and download them",
        "python3 sim/tx-drv/run.py collect",
        "python3 sim/tx-drv/record.py",
        "```", "",
        "## Environment", "",
        (f"- `klt` {', '.join(klts) or 'unknown'} and ngspice {', '.join(engines) or 'unknown'} "
        "(as reported by the returned `klt sim` reports)."),
        f"- Fleet runner `klt` {', '.join(runners) or 'unknown (no fleet report returned)'}.",
        "- The PDK is IHP SG13G2 through the `ihp-sg13g2` variant. "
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
           "No paired local and fleet results were available."),
        (f"- Files in `{record_id}/` include `points.csv`, `nominal.csv`, `crosschecks.csv` "
        "and `fleet.json`. Each verified CSV row includes SHA-256 hashes of the deck, "
        "netlist, waveform and scalars. Simulator output stays in scratch storage."), "",
    ]
    record_dir.mkdir(parents=True)
    for label, table in tables.items():
        run.write_csv(record_dir / f"{label}.csv", table)
    (record_dir / "fleet.json").write_text(json.dumps(
        {"grid": fleet, "nominal": nominal_fleet, "local": local_reports, "capacity_refusals": refusals,
         "reference_checks": checks, "fleet_crosschecks": cross},
        indent=1, sort_keys=True) + "\n")
    record_md.write_text("\n".join(md))
    return record_md


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, default=HERE / "_build" / "g135")
    parser.add_argument("--out", type=Path, default=HERE / "records")
    parser.add_argument("--supersedes", help="id of the earlier record")
    parser.add_argument("--note", default="", help="run circumstances to include in the record")
    parser.add_argument("--workers", type=int, default=1, choices=(1, 2), help="measurement processes")
    args = parser.parse_args()
    path = write_record(args.work.resolve(), dt.datetime.now(dt.timezone.utc), args.out.resolve(),
                        args.supersedes, args.note, args.workers)
    print(path.relative_to(REPO) if path.is_relative_to(REPO) else path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
