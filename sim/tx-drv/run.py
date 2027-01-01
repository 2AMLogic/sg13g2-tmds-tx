"""Plan, submit and collect the tx-drv bench through `klt sim` deck lists.

    plan        write every deck and batch requests into a work directory
    nominal     run the NOM decks (single units, so `klt sim` keeps them local)
    submit      send the G135 requests to the batch fleet
    crosscheck  run one named grid unit on this host, to compare with the fleet's
    collect     reduce every returned unit and write the per-point table

The work directory (default sim/tx-drv/_build/<name>) is scratch; `record.py`
revalidates the outputs to write the committed record. Multi-point runs always go to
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
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))

import bench
import reduce

DUT = REPO / "design" / "netlist" / bench.DUT_NETLIST
UNIT_TIMEOUT_S = 300
JOB_TIMEOUT_S = 2400
EXTREMES = (("lo", "lo"), ("lo", "hi"), ("hi", "lo"), ("hi", "hi"))


def conditions() -> list[dict]:
    """Rate x load x (bias extreme, duty extreme)."""
    return [
        {"rate_mhz": rate, "c_load": load, "bias": b, "duty": d,
         "prbs_periods": bench.POWER_PERIODS if load else 1}
        for rate in bench.RATES_MHZ for load in bench.C_LOADS_F for b, d in EXTREMES
    ]


def grid_points() -> list[bench.Point]:
    return [bench.Point(p, t, v, a, **cond)
            for cond in conditions() for p, t, v, a in bench.g135()]


def grid_request(point: bench.Point) -> str:
    """Split the longer loaded transients by process to fit the fleet job budget."""
    return f"{point.cond_id}_{point.process}" if point.c_load else point.cond_id


def nominal_points() -> list[bench.Point]:
    """NOM at nominal bias and duty: both rates and loads, and the section 5 power run."""
    points = [bench.nominal(rate, c_load=load)
              for rate in bench.RATES_MHZ for load in bench.C_LOADS_F]
    return points + [bench.nominal(74.25, prbs_periods=bench.POWER_PERIODS)]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_request(work: Path, name: str, points: list[bench.Point], backend: str) -> Path:
    decks = work / "decks"
    decks.mkdir(parents=True, exist_ok=True)
    netlist = decks / bench.DUT_NETLIST
    if not netlist.exists():
        shutil.copyfile(DUT, netlist)
    if sha256(netlist) != sha256(DUT):
        raise SystemExit("planned netlist differs from design, use a fresh --work directory")
    units = []
    for point in points:
        path = decks / f"{point.unit_id}.spice"
        deck = bench.compose(point)
        if path.exists() and path.read_text() != deck:
            raise SystemExit(f"{point.unit_id}: deck changed, use a fresh --work directory")
        if not path.exists():
            path.write_text(deck)
        units.append({"id": point.unit_id, "deck": f"decks/{path.name}",
                      "timeout_s": UNIT_TIMEOUT_S * point.prbs_periods,
                      "outputs": list(bench.OUTPUTS)})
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
    if any(work.iterdir()):
        raise SystemExit("plan needs an empty --work directory to isolate earlier runs")
    requests: dict[str, list[bench.Point]] = {}
    for point in grid_points():
        requests.setdefault(grid_request(point), []).append(point)
    for name, points in requests.items():
        write_request(work, name, points, "batch")
    for point in nominal_points():
        write_request(work, f"nom_{point.unit_id}", [point], "local")
    manifest = {
        "dut_netlist_sha256": sha256(DUT),
        "requests": sorted(requests), "grid_units": sum(map(len, requests.values())),
        "nominal_units": [p.unit_id for p in nominal_points()],
    }
    (work / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"{manifest['grid_units']} grid units in {len(requests)} requests, "
          f"{len(manifest['nominal_units'])} nominal units -> {work}")
    return 0


def execute(work: Path, name: str, backend: str, tag: str = "all") -> int:
    """A failed retry must never expose a previous attempt as its own output."""
    dest = work / "out" / name
    if dest.exists():
        previous = Path(tempfile.mkdtemp(prefix="previous-", dir=work))
        dest.rename(previous / name)
    argv = ["klt", "sim", str(work / f"{name}.request.json"), "--backend", backend,
            "-o", str(dest), "--report-out", str(dest / "report.json"), "--format", "json"]
    log = work / f"{name}.klt.log"
    if backend == "batch":
        argv += ["--wait-for-capacity", "600"]
        log = work / f"submit-{tag}-{name}.log"
    with log.open("w") as handle:
        code = subprocess.run(argv, stdout=handle, stderr=subprocess.STDOUT, check=False).returncode
    print(name, "exit", code, flush=True)
    return abs(code)


def cmd_nominal(args) -> int:
    return max(execute(args.work, f"nom_{p.unit_id}", "local") for p in nominal_points())


def cmd_submit(args) -> int:
    # The D1 version of klt handles deck lists as individual batch requests.
    planned = json.loads((args.work / "manifest.json").read_text())["requests"]
    names = args.only or planned
    if planned != sorted({grid_request(p) for p in grid_points()}):
        raise SystemExit("batch plan differs from this revision")
    if len(names) != len(set(names)) or not set(names) <= set(planned):
        raise SystemExit("submit needs distinct planned request names")
    with ThreadPoolExecutor(max_workers=args.max_in_flight) as pool:
        return max(pool.map(lambda name: execute(args.work, name, "batch", args.tag), names))


def cmd_crosscheck(args) -> int:
    """One local copy of a grid unit, always separate from the fleet's output."""
    point = {p.unit_id: p for p in grid_points()}[args.unit]
    name = f"xcheck_{point.unit_id}"
    write_request(args.work, name, [point], "local")
    return execute(args.work, name, "local")


def unit_dir(work: Path, point: bench.Point, request: str) -> Path:
    return work / "out" / request / point.unit_id


class MissingUnit(reduce.RunError):
    """Neither unit artifacts nor an execution result were returned."""


def verified_outputs(work: Path, point: bench.Point, request: str) -> tuple[dict, bytes, str]:
    """Verify the runner's completion record and the exact bytes we will grade."""
    unit = unit_dir(work, point, request)
    report_path = unit.parent / "report.json"
    if not unit.exists() and not report_path.exists():
        raise MissingUnit("no output returned")
    report = json.loads(report_path.read_text())
    matches = [item for item in report["units"]
               if isinstance(item, dict) and item.get("id") == point.unit_id]
    if not unit.exists() and not matches:
        raise MissingUnit("no output returned")
    completion = json.loads((unit / "unit.json").read_text())
    key, result = completion["key"], completion["result"]
    backend = "batch" if request == grid_request(point) else "local"
    if (completion["record_version"] != 1 or key["engine"] != "ngspice"
            or report["backend"] != backend or len(matches) != 1):
        raise reduce.RunError("missing or ambiguous klt execution record")
    name = f"{point.unit_id}.spice"
    digest = hashlib.sha256(bench.compose(point).encode()).hexdigest()
    netlist = sha256(DUT)
    if (key["deck"] != name or key["deck_sha256"] != digest
            or sha256(work / "decks" / name) != digest):
        raise reduce.RunError("executed or planned deck differs from this revision")
    if (key["includes"] != {bench.DUT_NETLIST: netlist}
            or sha256(work / "decks" / bench.DUT_NETLIST) != netlist):
        raise reduce.RunError("executed or planned netlist differs from this revision")
    for entry in (result, matches[0]):
        if (entry["id"] != point.unit_id or entry["status"] != "pass"
                or entry["exit_code"] != 0 or entry["timed_out"] is not False
                or entry["missing_outputs"] != [] or entry["deck"] != name
                or entry["deck_sha256"] != digest or sorted(entry["outputs"]) != list(bench.OUTPUTS)):
            raise reduce.RunError("klt unit failed, timed out or disagrees with execution record")
    outputs = {name: (unit / name).read_bytes() for name in bench.OUTPUTS}
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in outputs.items()}
    if sorted(key["outputs"]) != list(bench.OUTPUTS) or hashes != completion["output_sha256"]:
        raise reduce.RunError("measurements differ from klt output hashes")
    provenance = {"backend": backend, "deck_sha256": digest, "netlist_sha256": netlist,
                  "pads_sha256": hashes["pads.raw"], "scalars_sha256": hashes["scalars.txt"]}
    return provenance, outputs["pads.raw"], outputs["scalars.txt"].decode("ascii")


def collect_point(work: Path, point: bench.Point, request: str) -> dict:
    row = {"unit": point.unit_id, "request": request, "process": point.process, "temp_c": point.temp_c,
           "vdd1v2": point.vdd, "avcc": point.avcc, "rate_mhz": point.rate_mhz,
           "c_load_pf": point.c_load * 1e12, "bias": point.bias, "duty": point.duty,
           "status": "missing", "note": ""}
    try:
        provenance, raw, text = verified_outputs(work, point, request)
        row.update(provenance)
        result = reduce.reduce_run(point, text, raw)
        figures = reduce.worst(result)
        verdict = reduce.grade(point, figures)
    except MissingUnit as exc:
        row["note"] = str(exc)
        return row
    except OSError as exc:
        row["status"] = "error"
        row["note"] = f"missing or unreadable {Path(exc.filename).name}" if exc.filename else str(exc)
        return row
    except (ValueError, KeyError, TypeError) as exc:
        row["status"], row["note"] = "error", str(exc)
        return row
    # Short edge-only runs do not supply section 5 power evidence.
    if point.prbs_periods < bench.POWER_PERIODS:
        for key in result["power"]:
            del figures[key]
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
            writer.writerow({k: (f"{v:.12g}" if isinstance(v, float) else v)
                             for k, v in row.items()})


def collect(work: Path) -> dict[str, list[dict]]:
    grid = grid_points()
    return {
        "points": [collect_point(work, p, grid_request(p)) for p in grid],
        "nominal": [collect_point(work, p, f"nom_{p.unit_id}") for p in nominal_points()],
        "crosschecks": [collect_point(work, p, f"xcheck_{p.unit_id}") for p in grid
                        if (work / f"xcheck_{p.unit_id}.request.json").exists()],
    }


def cmd_collect(args) -> int:
    for label, table in collect(args.work).items():
        write_csv(args.work / f"{label}.csv", table)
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
