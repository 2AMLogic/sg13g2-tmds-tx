#!/usr/bin/env python3
"""Plan, submit and collect the tx-drv bench through `klt sim` deck lists.

    plan        write every deck and one request per condition into a work directory
    nominal     run the NOM decks (single units, so `klt sim` keeps them local)
    submit      send the G135 requests to the batch fleet
    crosscheck  run one named grid unit on this host, to compare with the fleet's
    collect     reduce every returned unit and write the per-point table

The work directory (default sim/tx-drv/_build/<name>) is scratch; `record.py`
turns its `points.csv` into the committed record. Multi-point runs always go to
the fleet: this script never starts ngspice itself.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))

import bench  # noqa: E402
import reduce  # noqa: E402

DUT = REPO / "design" / "netlist" / bench.DUT_NETLIST
UNIT_TIMEOUT_S = 300
JOB_TIMEOUT_S = 2400
EXTREMES = (("lo", "lo"), ("lo", "hi"), ("hi", "lo"), ("hi", "hi"))


def conditions() -> list[dict]:
    """Rate x load x (bias extreme, duty extreme): one request each."""
    return [
        {"rate_mhz": rate, "c_load": load, "bias": b, "duty": d}
        for rate in bench.RATES_MHZ for load in bench.C_LOADS_F for b, d in EXTREMES
    ]


def grid_points() -> list[bench.Point]:
    return [bench.Point(p, t, v, a, **cond)
            for cond in conditions() for p, t, v, a in bench.g135()]


def nominal_points() -> list[bench.Point]:
    """NOM at nominal bias and duty: both rates and loads, and the section 5 power run."""
    points = [bench.nominal(rate, c_load=load)
              for rate in bench.RATES_MHZ for load in bench.C_LOADS_F]
    return points + [bench.nominal(74.25, prbs_periods=10)]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_request(work: Path, name: str, points: list[bench.Point], backend: str,
                  keep_waveform: bool = True) -> Path:
    decks = work / "decks"
    decks.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DUT, decks / bench.DUT_NETLIST)
    units = []
    for point in points:
        raw = ("pads.raw" if keep_waveform and backend == "local" and point.prbs_periods == 1
               else None)
        (decks / f"{point.unit_id}.spice").write_text(bench.compose(point, raw))
        unit = {"id": point.unit_id, "deck": f"decks/{point.unit_id}.spice",
                "timeout_s": UNIT_TIMEOUT_S * point.prbs_periods}
        if raw:
            unit["outputs"] = [raw]
        units.append(unit)
    request = {"backend": backend, "engine": "ngspice",
               "models": {"pdk": bench.PDK_VARIANT}, "decks": units,
               "options": {"timeout_s": UNIT_TIMEOUT_S, "threads_per_worker": 1}}
    if backend == "batch":
        request["batch"] = {"capacity_wait_s": 600, "job_timeout_s": JOB_TIMEOUT_S}
    path = work / f"{name}.request.json"
    path.write_text(json.dumps(request, indent=1) + "\n")
    return path


def cmd_plan(args) -> int:
    work = args.work
    by_condition: dict[str, list[bench.Point]] = {}
    for point in grid_points():
        by_condition.setdefault(point.cond_id, []).append(point)
    for name, points in by_condition.items():
        write_request(work, name, points, "batch")
    for point in nominal_points():
        write_request(work, f"nom_{point.unit_id}", [point], "local")
    manifest = {
        "dut_netlist_sha256": sha256(DUT),
        "requests": sorted(by_condition), "grid_units": sum(map(len, by_condition.values())),
        "nominal_units": [p.unit_id for p in nominal_points()],
    }
    (work / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"{manifest['grid_units']} grid units in {len(by_condition)} requests, "
          f"{len(manifest['nominal_units'])} nominal units -> {work}")
    return 0


def klt_sim(argv: list[str], log: Path) -> int:
    with log.open("w") as handle:
        return subprocess.run(["klt", "sim", *argv], stdout=handle,
                              stderr=subprocess.STDOUT, check=False).returncode


def cmd_nominal(args) -> int:
    work, worst = args.work, 0
    for point in nominal_points():
        name = f"nom_{point.unit_id}"
        code = klt_sim([str(work / f"{name}.request.json"), "--backend", "local",
                        "-o", str(work / "out" / name), "--portable-paths",
                        "--format", "json"], work / f"{name}.klt.log")
        print(name, "exit", code)
        worst = max(worst, code)
    return worst


def cmd_submit(args) -> int:
    work = args.work
    names = args.only or json.loads((work / "manifest.json").read_text())["requests"]
    requests = [str(work / f"{name}.request.json") for name in names]
    argv = ["--batch-set", *requests, "--max-in-flight", str(args.max_in_flight),
            "--wait-for-capacity", "600", "--capacity-retries", "3",
            "--retry-interrupted", "2",
            "-o", str(work / "out"), "--format", "json"]
    code = klt_sim(argv, work / f"submit-{args.tag}.log")
    print("klt sim --batch-set exit", code)
    return code


def cmd_crosscheck(args) -> int:
    """One grid unit on this host, from the byte-identical deck the fleet ran."""
    work = args.work
    point = {p.unit_id: p for p in grid_points()}[args.unit]
    name = f"xcheck_{point.unit_id}"
    request = write_request(work, name, [point], "local", keep_waveform=False)
    code = klt_sim([str(request), "--backend", "local", "-o", str(work / "out" / name),
                    "--portable-paths", "--format", "json"], work / f"{name}.klt.log")
    print(name, "exit", code)
    return code


def unit_dir(work: Path, point: bench.Point, request: str) -> Path:
    return work / "out" / request / point.unit_id


def collect_point(work: Path, point: bench.Point, request: str) -> dict:
    row = {"unit": point.unit_id, "process": point.process, "temp_c": point.temp_c,
           "vdd1v2": point.vdd, "avcc": point.avcc, "rate_mhz": point.rate_mhz,
           "c_load_pf": point.c_load * 1e12, "bias": point.bias, "duty": point.duty,
           "status": "missing", "note": ""}
    stdout = unit_dir(work, point, request) / "stdout.bin"
    deck = work / "decks" / f"{point.unit_id}.spice"
    row["deck_sha256"] = sha256(deck) if deck.exists() else ""
    if not stdout.exists():
        row["note"] = "no output returned"
        return row
    row["stdout_sha256"] = sha256(stdout)
    try:
        result = reduce.reduce_run(point, stdout.read_text(errors="replace"))
    except reduce.RunError as exc:
        row["status"], row["note"] = "error", str(exc)
        return row
    figures = reduce.worst(result)
    verdict = reduce.grade(point, figures)
    row.update(figures)
    row["status"] = "ok"
    row["missed"] = " ".join(sorted(k for k, v in verdict.items() if v == "missed"))
    row["marginal"] = " ".join(sorted(k for k, v in verdict.items() if v == "marginal"))
    row["lane_delay_s"] = max(lane["delay_s"] for lane in result["lanes"].values())
    return row


def write_csv(path: Path, rows: list[dict]) -> None:
    keys: list[str] = []
    for row in rows:
        keys += [k for k in row if k not in keys]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v)
                             for k, v in row.items()})


def cmd_collect(args) -> int:
    work = args.work
    rows = [collect_point(work, point, point.cond_id) for point in grid_points()]
    write_csv(work / "points.csv", rows)
    nominal = [collect_point(work, point, f"nom_{point.unit_id}") for point in nominal_points()]
    write_csv(work / "nominal.csv", nominal)
    for label, table in (("grid", rows), ("nominal", nominal)):
        counts: dict[str, int] = {}
        for row in table:
            counts[row["status"]] = counts.get(row["status"], 0) + 1
        print(label, counts)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, default=HERE / "_build" / "g135")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan")
    sub.add_parser("nominal")
    submit = sub.add_parser("submit")
    submit.add_argument("--only", nargs="*", help="request names (default: all)")
    submit.add_argument("--max-in-flight", type=int, default=6)
    submit.add_argument("--tag", default="all")
    cross = sub.add_parser("crosscheck")
    cross.add_argument("unit", help="one grid unit id")
    sub.add_parser("collect")
    args = parser.parse_args()
    args.work = args.work.resolve()
    args.work.mkdir(parents=True, exist_ok=True)
    return {"plan": cmd_plan, "nominal": cmd_nominal, "submit": cmd_submit,
            "crosscheck": cmd_crosscheck, "collect": cmd_collect}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
