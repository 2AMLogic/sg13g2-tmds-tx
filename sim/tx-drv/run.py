"""Plan, submit and collect the tx-drv bench through `klt sim` deck lists.

    plan        write every deck and batch requests into a work directory
    nominal     run the NOM decks (single units, so `klt sim` keeps them local)
    submit      launch the G135 requests on the batch fleet and keep their job ids
    fetch       wait for the launched jobs and download each one once
    crosscheck  run one grid unit locally, optionally with a finer solver step
    collect     reduce every returned unit and write the per-point table

The work directory (default sim/tx-drv/_build/<name>) is scratch; `record.py`
revalidates the outputs to write the committed record. Multi-point runs always go to
the fleet: this script never starts ngspice itself.
"""
from __future__ import annotations

import argparse
import csv
import errno
import fcntl
import hashlib
import json
import multiprocessing
import re
import subprocess
import sys
import tempfile
import threading
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))

import bench
import reduce

DUT = REPO / "design" / "netlist" / bench.DUT_NETLIST
UNIT_TIMEOUT_S = 300
JOB_TIMEOUT_S = 2400
# Spec sections 2.1 and 4.1 pin IHP v0.3.0. A fleet worker stamps its PDK install
# with the SHA-256 of the store version, so the expected stamp follows from the pin.
PDK_VERSION = "0.3.0"
PDK_STAMP_SHA256 = hashlib.sha256(PDK_VERSION.encode()).hexdigest()
# SHA-256 of every ngspice library the decks reach, taken from the upstream v0.3.0 tag.
MODEL_PINS_PATH = HERE / f"models-v{PDK_VERSION}.json"
MODEL_PINS = json.loads(MODEL_PINS_PATH.read_text())
# ngspice reads an init file before the deck, so an extra option there changes the
# solution of an identical deck. The requests ask klt for its one-thread pin only.
SOLVER_INIT = ["set num_threads=1"]
# Job states klt never leaves. Any other state means the client stopped waiting.
FINAL_STATES = ("done", "failed", "timeout", "cancelled")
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


def request_files(name: str, points: list[bench.Point], backend: str) -> Iterator[tuple[Path, bytes]]:
    """Generate the exact inputs for both planning and read-only validation."""
    decks = Path("decks")
    yield decks / bench.DUT_NETLIST, DUT.read_bytes()
    units = []
    for point in points:
        path = decks / f"{point.deck_id}.spice"
        yield path, bench.compose(point).encode()
        # Fine steps can require more solver points than a long power run.
        timeout = UNIT_TIMEOUT_S * (bench.POWER_PERIODS if point.max_step_ps else point.prbs_periods)
        units.append({"id": point.unit_id, "deck": path.as_posix(),
                      "timeout_s": timeout,
                      "outputs": list(bench.OUTPUTS)})
    request = {"backend": backend, "engine": "ngspice",
               "models": {"pdk": bench.PDK_VARIANT}, "decks": units,
               "options": {"timeout_s": UNIT_TIMEOUT_S, "threads_per_worker": 1}}
    if backend == "batch":
        request["batch"] = {"capacity_wait_s": 600, "job_timeout_s": JOB_TIMEOUT_S}
    yield Path(f"{name}.request.json"), (json.dumps(request, indent=1) + "\n").encode()


def check_file(path: Path, expected: bytes) -> None:
    if not path.is_file() or path.read_bytes() != expected:
        raise SystemExit(f"{path.name} missing or changed, use a fresh --work directory")


def write_request(work: Path, name: str, points: list[bench.Point], backend: str) -> Path:
    (work / "decks").mkdir(parents=True, exist_ok=True)
    request = work / f"{name}.request.json"
    for relative, data in request_files(name, points, backend):
        path = work / relative
        if path != request and path.exists():
            check_file(path, data)
        else:
            path.write_bytes(data)
    return request


def grid_requests() -> dict[str, list[bench.Point]]:
    requests: dict[str, list[bench.Point]] = {}
    for point in grid_points():
        requests.setdefault(grid_request(point), []).append(point)
    return requests


def plan_manifest(requests: dict[str, list[bench.Point]]) -> dict:
    return {
        "dut_netlist_sha256": sha256(DUT),
        "requests": sorted(requests), "grid_units": sum(map(len, requests.values())),
        "nominal_units": [p.unit_id for p in nominal_points()],
    }


def checked_manifest(work: Path, requests: dict[str, list[bench.Point]]) -> dict:
    manifest = json.loads((work / "manifest.json").read_text())
    if manifest != plan_manifest(requests):
        raise SystemExit("plan or netlist differs from this revision, use a fresh --work directory")
    return manifest


def cmd_plan(args) -> int:
    work = args.work
    if any(work.iterdir()):
        raise SystemExit("plan needs an empty --work directory to isolate earlier runs")
    requests = grid_requests()
    for name, points in requests.items():
        write_request(work, name, points, "batch")
    for point in nominal_points():
        write_request(work, f"nom_{point.unit_id}", [point], "local")
    manifest = plan_manifest(requests)
    (work / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"{manifest['grid_units']} grid units in {len(requests)} requests, "
          f"{len(manifest['nominal_units'])} nominal units -> {work}")
    return 0


def publish(work: Path, name: str, staged: Path) -> Path:
    """Move a finished attempt to its permanent number. Published attempts never change.

    Every attempt holds at least its log, and a rename never replaces a directory
    with contents. If another download takes the number first, take the next one.
    """
    parent = work / "out" / name
    parent.mkdir(parents=True, exist_ok=True)
    while True:
        number = 1 + max((int(p.name) for p in parent.iterdir()), default=0)
        try:
            return staged.rename(parent / f"{number:03d}")
        except OSError as exc:
            if exc.errno not in (errno.ENOTEMPTY, errno.EEXIST):
                raise


def execute(work: Path, name: str, backend: str, *extra: str) -> tuple[int, Path]:
    """Run klt once in a staging directory, then publish whatever it left there.

    A failed attempt is published too, so it can never expose an earlier
    attempt's output as its own.
    """
    staging = work / "staging"
    staging.mkdir(exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix=f"{name}-", dir=staging))
    argv = ["klt", "sim", str(work / f"{name}.request.json"), "--backend", backend, *extra,
            "-o", str(staged), "--report-out", str(staged / "report.json"), "--format", "json"]
    env = bench.local_env(staged) if backend == "local" else None
    with (staged / "klt.log").open("w") as handle:
        code = subprocess.run(argv, stdout=handle, stderr=subprocess.STDOUT, check=False, env=env).returncode
    attempt = publish(work, name, staged)
    print(name, attempt.name, "exit", code, flush=True)
    return abs(code), attempt


def valid_job_id(value) -> bool:
    """klt batch id alphabet, with no option or relative-path prefix."""
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value) is not None


def read_jobs(path: Path) -> dict[str, str]:
    def unique(pairs):
        jobs = dict(pairs)
        if len(jobs) != len(pairs):
            raise SystemExit(f"{path}: duplicate request name")
        return jobs

    try:
        jobs = json.loads(path.read_text(), object_pairs_hook=unique)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"cannot read jobs from {path}: {exc}") from exc
    if not isinstance(jobs, dict):
        raise SystemExit(f"{path}: expected a mapping of requests to job ids")
    for name, job_id in jobs.items():
        if not valid_job_id(job_id):
            raise SystemExit(f"{path}: invalid job id for {name!r}")
    return jobs


def load_jobs(work: Path) -> dict[str, str]:
    path = work / "jobs.json"
    return read_jobs(path) if path.exists() else {}


def save_jobs(work: Path, jobs: dict[str, str]) -> None:
    partial = work / "jobs.json.partial"
    partial.write_text(json.dumps(jobs, indent=1, sort_keys=True) + "\n")
    partial.replace(work / "jobs.json")


JOBS_LOCK = threading.Lock()  # sibling launch threads share the process lock


def set_job(work: Path, name: str, job_id: str) -> None:
    """Record a launch at once: the job outlives this process and this host."""
    with JOBS_LOCK:
        jobs = load_jobs(work)
        jobs[name] = job_id
        save_jobs(work, jobs)


def launch(work: Path, name: str) -> int:
    """Start one fleet job without waiting for its result.

    An earlier job id of the request is replaced only once the new launch is
    accepted, so a refused launch never loses a job that is already running.
    """
    logs = work / "submit"
    logs.mkdir(exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix=f"{name}-", dir=logs))
    argv = ["klt", "sim", str(work / f"{name}.request.json"), "--backend", "batch",
            "--submit-only", "--wait-for-capacity", "600", "-o", str(staged), "--format", "json"]
    with (staged / "klt.log").open("w") as log:
        done = subprocess.run(argv, stdout=subprocess.PIPE, stderr=log, text=True, check=False)
    (staged / "submit.json").write_text(done.stdout)
    try:
        receipt = json.loads(done.stdout)
        job_id = receipt["job_id"] if receipt["status"] == "submitted" else None
    except (ValueError, KeyError, TypeError):
        job_id = None
    if done.returncode or not valid_job_id(job_id):
        print(name, "not launched, exit", done.returncode, flush=True)
        return abs(done.returncode) or 1
    set_job(work, name, job_id)
    print(name, job_id, flush=True)
    return 0


def cmd_nominal(args) -> int:
    return max(execute(args.work, f"nom_{p.unit_id}", "local")[0] for p in nominal_points())


@contextmanager
def job_lock(work: Path):
    """Only writers must serialize selection through publication of job ids."""
    # Lock a stable inode: each accepted launch replaces jobs.json.
    with (work / "jobs.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def plan_snapshot(args) -> tuple[dict[str, list[bench.Point]], dict[str, str]]:
    """Read and validate one complete version of the atomically replaced jobs.json."""
    planned = grid_requests()
    checked_manifest(args.work, planned)
    only = args.only
    if only is not None and (not only or len(only) != len(set(only)) or not set(only) <= set(planned)):
        raise SystemExit("--only needs one or more distinct planned request names")
    jobs = load_jobs(args.work)
    if unknown := jobs.keys() - set(planned):
        raise SystemExit(f"unplanned requests in jobs.json: {sorted(unknown)}")
    return planned, jobs


def cmd_submit(args) -> int:
    """Launch the requests that have no job yet. --only relaunches the ones it names."""
    with job_lock(args.work):
        planned, jobs = plan_snapshot(args)
        names = args.only if args.only is not None else sorted(planned.keys() - jobs.keys())
        if not names:
            print("every request already has a job")
            return 0
        # Check the entire selection before the first launch. Never repair a
        # stale plan in place: saved jobs may have executed its original files.
        for name in names:
            for relative, data in request_files(name, planned[name], "batch"):
                check_file(args.work / relative, data)
        with ThreadPoolExecutor(max_workers=args.max_in_flight) as pool:
            return max(pool.map(lambda name: launch(args.work, name), names))


def cmd_fetch(args) -> int:
    """Download each launched job once. --jobs adopts job ids launched from another host.

    A wait that ends before the job does is not a download. The next fetch
    attaches to the same job again.
    """
    # Without an import we can fetch published jobs even during a capacity wait.
    with job_lock(args.work) if args.jobs else nullcontext():
        planned, jobs = plan_snapshot(args)
        if args.jobs:
            imported = read_jobs(args.jobs)
            if unknown := imported.keys() - set(planned):
                raise SystemExit(f"unplanned requests in {args.jobs}: {sorted(unknown)}")
            for name, job_id in imported.items():
                if name in jobs and jobs[name] != job_id:
                    raise SystemExit(f"{name} already has a different job in this plan")
            jobs.update(imported)
        names = args.only
        if names is not None and (missing := set(names) - jobs.keys()):
            raise SystemExit(f"no launched job for {sorted(missing)}")
        if args.jobs:
            save_jobs(args.work, jobs)
    # Download the selected snapshot without holding up new submissions.
    if names is None:
        names = sorted(jobs.keys() - attempts(args.work, jobs).keys())
    if not names:
        print("no launched job left to fetch")
        return 0
    with ThreadPoolExecutor(max_workers=args.max_in_flight) as pool:
        return max(pool.map(
            lambda name: execute(args.work, name, "batch", "--attach", jobs[name])[0], names))


def cmd_crosscheck(args) -> int:
    """One local copy of a grid unit, always separate from the fleet's output."""
    point = {p.unit_id: p for p in grid_points()}.get(args.unit)
    if point is None:
        raise SystemExit(f"unknown grid unit: {args.unit}")
    if args.max_step_ps is not None:
        if point.c_load:
            raise SystemExit("--max-step-ps requires a zero-load grid unit")
        point = replace(point, max_step_ps=args.max_step_ps)
    name = f"xcheck_{point.deck_id}"
    write_request(args.work, name, [point], "local")
    return execute(args.work, name, "local")[0]


@dataclass(frozen=True)
class Attempt:
    """One published execution of a request, with its report read exactly once."""

    path: Path
    report: dict

    @property
    def remote(self) -> dict:
        return mapping(mapping(self.report.get("environment")).get("remote"))

    @property
    def job_id(self) -> str | None:
        return self.remote.get("job_id")

    @property
    def finished(self) -> bool:
        """Whether the fleet job had ended, so that attaching again can add nothing."""
        return self.remote.get("state") in FINAL_STATES


def mapping(value) -> dict:
    """Untrusted report metadata: anything that is not an object carries nothing."""
    return value if isinstance(value, dict) else {}


def read_attempt(path: Path) -> Attempt:
    try:
        report = json.loads((path / "report.json").read_bytes())
    except (OSError, ValueError):
        report = {}
    return Attempt(path, mapping(report))


def attempts(work: Path, jobs: dict[str, str] | None = None) -> dict[str, Attempt]:
    """The attempt that answers each request.

    A grid request is answered only by the job saved for it, so a late download
    of a replaced job never counts, whatever its number. Until the saved job has
    ended and been downloaded the request has no attempt: klt also writes a report
    when it stops waiting for a job that is still running. A local request is
    answered by its newest run.

    Resolve this once per table or record. Later launches and downloads cannot
    change the rows or job metadata of a selection already made.
    """
    jobs = load_jobs(work) if jobs is None else jobs
    grid = {grid_request(p) for p in grid_points()}
    chosen = {}
    for parent in sorted((work / "out").glob("*")):
        found = [read_attempt(p) for p in sorted(parent.iterdir(), key=lambda p: int(p.name))]
        if parent.name in grid:
            found = [a for a in found
                     if parent.name in jobs and a.job_id == jobs[parent.name] and a.finished]
        if found:
            chosen[parent.name] = found[-1]
    return chosen


class MissingUnit(reduce.RunError):
    """Neither unit artifacts nor an execution result were returned."""


def verify_models(report: dict, unit: dict, completion: dict, backend: str) -> None:
    """Require the executed models to be the PDK release the spec pins.

    A fleet worker stamps its PDK install. A local report has no stamp, so the
    hashes of the files the run loaded are its evidence. klt's own verdict
    compares the worker with the submitting host. `not_comparable` there says
    only that this host has no stamp of the same kind, and the worker's stamp is
    still compared with the pin here. Any other verdict but `match` is refused.
    Per-file hashes that are
    present must match on either backend. The OSDI files are compiled after
    installation, so the release does not pin them.

    The report and the unit's completion record each carry model evidence. They
    must agree, or the report may describe another execution of the same deck.
    """
    if backend == "batch":
        worker = report["environment"]["remote"]["worker_environment"]
        pdk = worker["pdk"]
        found = (pdk["variant"], pdk["install"]["version"], pdk["stamp_sha256"],
                 pdk["stamp_scope"], pdk["models_staged"])
        verdict = worker["pdk_stamp_comparison"]["status"]
        if (found != (bench.PDK_VARIANT, PDK_VERSION, PDK_STAMP_SHA256, "executed", False)
                or verdict not in ("match", "not_comparable")):
            raise reduce.RunError(
                f"worker models are not {bench.PDK_VARIANT} {PDK_VERSION}: {found}, {verdict}")
        stamp = completion["worker_pdk"]
        if any(stamp[field] != pdk[field] for field in ("variant", "stamp_sha256")):
            raise reduce.RunError("report and completion record name different worker models")
    files = unit.get("host_resolved_files")
    # The completion key hashes the files the deck names directly, before the run.
    named = {item["target"]: item["sha256"] for item in completion["key"].get("host_resolved", [])}
    if (completion["result"].get("host_resolved_files") != files
            or files is not None and not named.items() <= files["sha256"].items()):
        raise reduce.RunError("report and completion record list different model files")

    def libraries(hashes):
        return {name.removeprefix(f"{bench.MODELS}/"): digest for name, digest in hashes.items()
                if not name.endswith(".osdi")}

    if files is None and backend == "batch":    # the runner predates per-file hashes
        pinned = libraries(named).items() <= MODEL_PINS.items()
    else:
        pinned = files["complete"] is True and libraries(files["sha256"]) == MODEL_PINS
    if not pinned:
        raise reduce.RunError(f"executed model files are not {bench.PDK_VARIANT} {PDK_VERSION}")


def verify_solver_init(report: dict, backend: str, unit: Path) -> dict[str, str]:
    """Check klt's generated lines and, for local runs, both startup files."""
    host = report["environment"]
    if backend == "batch":
        host = host["remote"]["worker_environment"]
    init = host.get("ngspice_init")
    if init is None:
        raise reduce.RunError("the executing host recorded no ngspice init settings")
    if init["lines"] != SOLVER_INIT:
        raise reduce.RunError(f"ngspice init settings are not the bench's {SOLVER_INIT}: "
                              f"{init['source']} {init['lines']}")
    settings = {"ngspice_init": "; ".join(init["lines"])}
    if backend == "local":
        digest = sha256(unit.parent / "spinit")
        if digest != sha256(bench.SPINIT):
            raise reduce.RunError("system spinit differs from the harness")
        if (unit / ".spiceinit").read_bytes() != ("\n".join(SOLVER_INIT) + "\n").encode():
            raise reduce.RunError("local .spiceinit differs from the generated settings")
        settings["spinit_sha256"] = digest
    return settings


def verified_outputs(work: Path, point: bench.Point, request: str,
                     attempt: Attempt | None) -> tuple[dict, bytes, str]:
    """Verify the runner's completion record and the exact bytes we will grade."""
    if attempt is None:
        raise MissingUnit("no output returned")
    unit, report = attempt.path / point.unit_id, attempt.report
    if not unit.exists() and not report:
        raise MissingUnit("no output returned")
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
    name = f"{point.deck_id}.spice"
    digest = hashlib.sha256(bench.compose(point).encode()).hexdigest()
    netlist = sha256(DUT)
    if (key["deck"] != name or key["deck_sha256"] != digest
            or sha256(work / "decks" / name) != digest):
        raise reduce.RunError("executed or planned deck differs from this revision")
    if (key["includes"] != {bench.DUT_NETLIST: netlist}
            or sha256(work / "decks" / bench.DUT_NETLIST) != netlist):
        raise reduce.RunError("executed or planned netlist differs from this revision")
    row = matches[0]
    # klt appends a staged .spiceinit after its own generated lines. The
    # bench has no auxiliary inputs, even on workers predating result hashes.
    if key.get("inputs") != {} or row.get("input_sha256") != {}:
        raise reduce.RunError("unexpected or unverified klt deck inputs")
    for entry in (result, row):
        if (entry["id"] != point.unit_id or entry["status"] != "pass"
                or entry["exit_code"] != 0 or entry["timed_out"] is not False
                or entry["missing_outputs"] != [] or entry["deck"] != name
                or entry["deck_sha256"] != digest or sorted(entry["outputs"]) != list(bench.OUTPUTS)):
            raise reduce.RunError("klt unit failed, timed out or disagrees with execution record")
    if (row["output_sha256"] != completion["output_sha256"] or row["include_sha256"] != key["includes"]
            or any(row[field] != result[field] for field in row.keys() & result.keys())):
        raise reduce.RunError("report and completion record describe different executions")
    verify_models(report, row, completion, backend)
    settings = verify_solver_init(report, backend, unit)
    outputs = {name: (unit / name).read_bytes() for name in bench.OUTPUTS}
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in outputs.items()}
    if sorted(key["outputs"]) != list(bench.OUTPUTS) or hashes != completion["output_sha256"]:
        raise reduce.RunError("measurements differ from klt output hashes")
    provenance = {"backend": backend, "attempt": attempt.path.name, "deck_sha256": digest, "netlist_sha256": netlist,
                  **settings, "pads_sha256": hashes["pads.raw"], "scalars_sha256": hashes["scalars.txt"]}
    return provenance, outputs["pads.raw"], outputs["scalars.txt"].decode("ascii")


def collect_point(work: Path, point: bench.Point, request: str, attempt: Attempt | None) -> dict:
    row = {"unit": point.unit_id, "request": request, "process": point.process, "temp_c": point.temp_c,
           "vdd1v2": point.vdd, "avcc": point.avcc, "rate_mhz": point.rate_mhz,
           "c_load_pf": point.c_load * 1e12, "bias": point.bias, "duty": point.duty,
           "status": "missing", "note": ""}
    if point.max_step_ps is not None:
        row["max_step_ps"] = point.max_step_ps
    try:
        provenance, raw, text = verified_outputs(work, point, request, attempt)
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
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        row["status"] = "error"
        row["note"] = str(exc) if isinstance(exc, ValueError) else f"malformed klt metadata: {exc!r}"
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


def collect(work: Path, chosen: dict[str, Attempt], workers: int = 1) -> dict[str, list[dict]]:
    """Every table from one selection of attempts, whatever the number of processes."""
    def rows(points, name):
        args = [(work, p, name(p), chosen.get(name(p))) for p in points]
        if workers == 1:
            return [collect_point(*a) for a in args]
        with ProcessPoolExecutor(workers, multiprocessing.get_context("fork")) as pool:
            return list(pool.map(collect_point, *zip(*args), chunksize=8)) if args else []

    grid = grid_points()
    requests = {path.name for path in work.glob("xcheck_*.request.json")}
    checks = []
    for point in grid:
        variants = [point]
        if not point.c_load:
            variants.extend(replace(point, max_step_ps=step) for step in bench.CHECK_STEPS_PS)
        checks.extend(p for p in variants if f"xcheck_{p.deck_id}.request.json" in requests)
    return {
        "points": rows(grid, grid_request),
        "nominal": rows(nominal_points(), lambda p: f"nom_{p.unit_id}"),
        "crosschecks": rows(checks, lambda p: f"xcheck_{p.deck_id}"),
    }


EDGE_MINIMA = {
    f"e2{phase}_{key}_min_s": f"E2({phase}) {direction}"
    for phase in "ab" for key, direction in (("tr", "rise"), ("tf", "fall"))
}


def fastest_edge(row: dict) -> tuple[float, str]:
    """Fastest 20–80 % transition over both E2 phases and directions."""
    return min((float(row[key]), label) for key, label in EDGE_MINIMA.items())


def limiting_row(good: list[dict], column: str, sign: int) -> dict:
    """Smallest margin among verified rows, breaking exact ties in grid order."""
    pick = min if sign > 0 else max  # lower or upper bound
    return pick(good, key=lambda row: float(row[column]))


def zero_load_duty_partners() -> dict[str, str]:
    """Pair planned units even if one duty has no fleet result yet."""
    opposite = {"lo": "hi", "hi": "lo"}
    return {p.unit_id: replace(p, duty=opposite[p.duty]).unit_id
            for p in grid_points() if not p.c_load}


def cmd_collect(args) -> int:
    tables = collect(args.work, attempts(args.work), args.workers)
    for label, table in tables.items():
        write_csv(args.work / f"{label}.csv", table)
        counts: dict[str, int] = {}
        for row in table:
            counts[row["status"]] = counts.get(row["status"], 0) + 1
        print(label, counts)
    # A unit can limit one phase or direction without having the fastest
    # edge overall. Select all four bounds before rounding or deduplicating.
    partners = zero_load_duty_partners()
    for rate in bench.RATES_MHZ:
        zero = [r for r in tables["points"] if r["rate_mhz"] == rate and not r["c_load_pf"]]
        good = [r for r in zero if r["status"] == "ok"]
        if good:
            worst = min(good, key=lambda r: fastest_edge(r)[0])
            edge, label = fastest_edge(worst)
            print(f"{rate:g} MHz zero load ({len(good)}/{len(zero)} verified), fastest UI/32 edge "
                  f"{label} {edge * 1e12:.2f} ps at {worst['unit']}")
            limits: dict[str, list[str]] = {}
            for column, label in EDGE_MINIMA.items():
                unit = limiting_row(good, column, 1)["unit"]
                limits.setdefault(unit, []).append(label)
            print("Zero-load units to recheck" + (" (provisional)" if len(good) < len(zero) else ""))
            for unit, labels in limits.items():
                print(f"  {unit} for {', '.join(labels)}")
                # A finer step can reverse which clock duty is faster.
                if (other := partners.get(unit)) and other not in limits:
                    print(f"  {other} for the other clock duty")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, default=HERE / "_build" / "g135")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan")
    sub.add_parser("nominal")
    submit = sub.add_parser("submit")
    submit.add_argument("--only", nargs="+", help="request names, relaunched if they have a job (default: requests without a job)")
    submit.add_argument("--max-in-flight", type=int, default=6)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("--only", nargs="+", help="request names (default: jobs not fetched yet)")
    fetch.add_argument("--jobs", type=Path, help="jobs.json from the host that launched them")
    fetch.add_argument("--max-in-flight", type=int, default=6)
    cross = sub.add_parser("crosscheck")
    cross.add_argument("unit", help="one grid unit id")
    cross.add_argument("--max-step-ps", type=int, choices=bench.CHECK_STEPS_PS,
                       help="refine a zero-load transient (default: same UI/32 deck as the fleet)")
    table = sub.add_parser("collect")
    table.add_argument("--workers", type=int, default=1, choices=(1, 2), help="measurement processes")
    args = parser.parse_args()
    args.work = args.work.resolve()
    args.work.mkdir(parents=True, exist_ok=True)
    return {"plan": cmd_plan, "nominal": cmd_nominal, "submit": cmd_submit, "fetch": cmd_fetch,
            "crosscheck": cmd_crosscheck, "collect": cmd_collect}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
