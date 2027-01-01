"""Checks on the tx-drv bench composer, its reduction and the independent reference."""

import bisect
import datetime as dt
import fcntl
import json
import multiprocessing
import os
import struct
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
from dataclasses import replace
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "sim" / "tx-drv"))

import bench
import record
import reduce
import reference
import run


def scalars(point):
    lines = [f"UNIT {point.unit_id}", "R ivdd -0.001", "R iavcc -0.0405",
             "R irext 0.00025", "R ipin 0.0005", "R vcasc 1.88", "R vbn 0.43",
             "R vbl 0.79", "R vrext 1.05"]
    lines += [f"R pterm_{n}{s} 0.0025" for n in bench.LANES for s in "pn"]
    lines += [f"R {name} 1.0" for name, _, _ in bench.stress_probes()]
    return "\n".join(lines + ["DONE", ""])


def synthetic_raw(point, swing=0.5, edge=150e-12, skew=20e-12, delay=300e-12,
                  droop=0.0, reference_swing=None, edges=None, skews=None, extra=None):
    """Build piecewise-linear pad traces with independent edge and skew overrides."""
    traces = {}
    for lane in bench.LANES:
        bits = bench.lane_bits(lane, point.prbs_periods)
        for side in "pn":
            name = f"v(tx{lane}{side})"

            def level(k, bits=bits, side=side):
                amplitude = reference_swing if k < 50 and reference_swing else swing
                high = bool(bits[k]) == (side == "p")
                return point.avcc - (droop if high else amplitude)

            knots = [(0.0, level(0))]
            for k in range(1, len(bits)):
                if level(k) == level(k - 1):
                    continue
                width = (edges or {}).get((lane, k), edge)
                offset = (skews or {}).get((lane, k), skew) * (-0.5 if side == "p" else 0.5)
                center = bench.bit_start(point, k) + delay + offset
                knots += [(center - width / 2, level(k - 1)), (center + width / 2, level(k))]
            knots.extend((extra or {}).get(name, []))
            knots.append((bench.t_stop(point), level(len(bits) - 1)))
            traces[name] = sorted(knots)
    time = sorted({t for knots in traces.values() for t, _ in knots})
    columns = [time]
    for knots in traces.values():
        ts, vs = zip(*knots)
        column = []
        for t in time:
            j = bisect.bisect_left(ts, t)
            if t == ts[j]:
                column.append(vs[j])
            else:
                f = (t - ts[j - 1]) / (ts[j] - ts[j - 1])
                column.append(vs[j - 1] + (vs[j] - vs[j - 1]) * f)
        columns.append(column)
    names = ["time", *traces]
    header = ("Title: synthetic\nPlotname: Transient Analysis\nFlags: real\n"
              f"No. Variables: {len(names)}\nNo. Points: {len(time)}\nVariables:\n")
    header += "".join(f"\t{i}\t{name}\tvoltage\n" for i, name in enumerate(names))
    return header.encode() + b"Binary:\n" + b"".join(struct.pack("<9d", *row) for row in zip(*columns))


def measure(point, **changes):
    return reduce.reduce_run(point, scalars(point), synthetic_raw(point, **changes))


INIT = {"source": "thread_pin", "lines": ["set num_threads=1"], "sha256": "sha256:" + "3" * 64}
WORKER = {"ngspice_init": INIT, "pdk": {"variant": bench.PDK_VARIANT, "install": {"version": "0.3.0"},
                  "stamp_sha256": run.PDK_STAMP_SHA256, "stamp_scope": "executed",
                  "stamp_text": "store:0.3.0", "models_staged": False},
          "pdk_stamp_comparison": {"status": "match"}}

MODEL_FILES = {"complete": True, "sha256": {
    **{f"{bench.MODELS}/{name}": digest for name, digest in run.MODEL_PINS.items()},
    f"{bench.OSDI}/psp103.osdi": "compiled on the host"}}
DIRECT_MODELS = (f"{bench.MODELS}/cornerMOSlv.lib", f"{bench.OSDI}/psp103.osdi")


def other_models(name="cornerMOSlv.lib"):
    return {"complete": True, "sha256": {**MODEL_FILES["sha256"], f"{bench.MODELS}/{name}": "0" * 64}}


def completed(work, point, request, text=None, attempt="001", job_id="job-a", out=None,
              files=MODEL_FILES, **changes):
    """A klt unit.json and request report with the same execution identities.

    `files` are the models a local run loaded. The fleet runner lists none.
    Without `out`, publish the attempt and save its job as the request's own.
    """
    backend = "batch" if request == run.grid_request(point) else "local"
    run.write_request(work, request, [point], backend)
    unit = (out or work / "out" / request / attempt) / point.unit_id
    unit.mkdir(parents=True, exist_ok=True)
    name = f"{point.deck_id}.spice"
    (unit / "pads.raw").write_bytes(synthetic_raw(point, **changes))
    (unit / "scalars.txt").write_text(scalars(point) if text is None else text)
    key = {"deck": name, "engine": "ngspice", "deck_sha256": run.sha256(work / "decks" / name),
           "inputs": {}, "includes": {bench.DUT_NETLIST: run.sha256(run.DUT)}, "outputs": list(bench.OUTPUTS)}
    result = {"id": point.unit_id, "status": "pass", "exit_code": 0, "timed_out": False,
              "deck": name, "deck_sha256": key["deck_sha256"], "missing_outputs": [],
              "outputs": list(bench.OUTPUTS), "stdout_sha256": "1" * 64}
    hashes = {f: run.sha256(unit / f) for f in bench.OUTPUTS}
    evidence = {"record_version": 1, "key": key, "result": result, "output_sha256": hashes}
    row = {**result, "output_sha256": hashes, "include_sha256": key["includes"], "input_sha256": {},
           "host_resolved_files": None}
    environment = {}
    if backend == "local":
        (unit.parent / "spinit").write_bytes(bench.SPINIT.read_bytes())
        (unit / ".spiceinit").write_text("set num_threads=1\n")
        environment["ngspice_init"] = INIT
        row["host_resolved_files"] = files
        evidence["result"] = row
        if files:
            key["host_resolved"] = [{"target": f, "sha256": files["sha256"][f]} for f in DIRECT_MODELS]
    else:
        evidence["worker_pdk"] = {"variant": bench.PDK_VARIANT, "stamp_sha256": run.PDK_STAMP_SHA256}
        environment["remote"] = {"job_id": job_id, "state": "done", "worker_environment": WORKER}
        if out is None:
            run.set_job(work, request, job_id)
    (unit / "unit.json").write_text(json.dumps(evidence))
    report = unit.parent / "report.json"
    units = json.loads(report.read_text())["units"] if report.exists() else []
    report.write_text(json.dumps({"backend": backend, "units": units + [row], "environment": environment}))
    return unit


def edit(path, change):
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))


def collect_one(work, point, request):
    return run.collect_point(work, point, request, run.attempts(work).get(request))


def small_grid():
    """Keep real plans and both load types without composing thousands of decks."""
    groups = run.grid_requests()
    points = [p for name in sorted(groups)[:6] for p in groups[name][:2]]
    return patch.object(run, "grid_points", return_value=points)


class Stimulus(unittest.TestCase):
    def test_prbs7_has_period_127_and_64_ones(self):
        seq = bench.prbs7(254)
        self.assertEqual(seq[:127], seq[127:])
        self.assertEqual(sum(seq[:127]), 64)
        self.assertTrue(all(seq[:127] != seq[s:s + 127] for s in range(1, 127)))

    def test_data_lane_opens_with_the_level_reference_sequence(self):
        bits = bench.lane_bits("0")
        self.assertEqual(bits[:50], [0] * 10 + [1] * 10 + [0] * 10 + [1] * 10 + [0] * 10)
        self.assertEqual(bits[50:177], bench.prbs7(127))
        self.assertEqual(len(bits) % 2, 0)

    def test_data_lanes_carry_different_prbs_phases(self):
        self.assertEqual(len({tuple(bench.lane_bits(n)[50:177]) for n in "012"}), 3)

    def test_clock_lane_sends_five_low_then_five_high(self):
        bits = bench.lane_bits("c")
        for start in range(0, 170, 10):
            self.assertEqual(bits[start:start + 10], [0] * 5 + [1] * 5)

    def test_bit_timing_follows_the_clock_duty(self):
        for duty in ("lo", "nom", "hi"):
            point = bench.nominal(duty=duty)
            period = 2 * point.ui
            self.assertAlmostEqual(bench.bit_start(point, 4) - bench.bit_start(point, 2), period)
            self.assertAlmostEqual(bench.bit_start(point, 3) - bench.bit_start(point, 2),
                                   bench.DUTY[duty] * period)
            self.assertAlmostEqual(bench.bit_width(point, 2) + bench.bit_width(point, 3), period)

    def test_power_window_is_whole_prbs_periods(self):
        for periods in (1, 10):
            point = bench.nominal(prbs_periods=periods)
            start, stop = bench.power_window(point)
            self.assertAlmostEqual((stop - start) / point.ui, 127 * periods, places=6)
            self.assertLess(stop, bench.t_stop(point))


    def test_even_period_count_keeps_final_transition(self):
        point = bench.nominal(prbs_periods=10)
        self.assertEqual(bench.last_bit(point), 1320)
        for lane in "12":
            bits = bench.lane_bits(lane, point.prbs_periods)
            self.assertNotEqual(bits[1318], bits[1319])


class Grid(unittest.TestCase):
    def test_grid_power_spans_127_characters_for_every_loaded_condition(self):
        grid = run.grid_points()
        self.assertEqual(len({run.grid_request(p) for p in grid}), 48)
        for p in grid:
            if p.c_load:
                a, b = bench.power_window(p)
                self.assertAlmostEqual((b - a) / p.ui, 1270, places=6)
                self.assertLess(b, bench.t_stop(p))
            else:
                self.assertEqual(p.prbs_periods, 1)

    def test_g135_is_the_full_factorial_and_holds_nom(self):
        points = bench.g135()
        self.assertEqual(len(points), 135)
        self.assertEqual(len(set(points)), 135)
        self.assertIn(("tt", 27.0, 1.20, 3.300), points)

    def test_loaded_deck_uses_the_full_window_for_each_power_measurement(self):
        point = run.grid_points()[0]
        start, end = bench.power_window(point)
        deck = bench.compose(point)
        measurements = [line for line in deck.splitlines() if line.startswith("meas tran q avg")]
        self.assertEqual(len(measurements), 16)
        for line in measurements:
            self.assertTrue(line.endswith(f"from={start:.12e} to={end:.12e}"))

    def test_grid_crosses_rates_loads_and_both_extremes(self):
        points = run.grid_points()
        self.assertEqual(len(points), 135 * 2 * 2 * 4)
        self.assertEqual(len({p.unit_id for p in points}), len(points))
        for rate in bench.RATES_MHZ:
            for load in bench.C_LOADS_F:
                seen = {(p.bias, p.duty) for p in points
                        if p.rate_mhz == rate and p.c_load == load}
                self.assertEqual(seen, {("lo", "lo"), ("lo", "hi"), ("hi", "lo"), ("hi", "hi")})
        self.assertLess(bench.BIAS["lo"][0] / bench.BIAS["lo"][1],
                        bench.BIAS["hi"][0] / bench.BIAS["hi"][1])


class Deck(unittest.TestCase):
    def test_local_step_changes_only_tran_maximum_and_keeps_grid_deck(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(run, "execute", return_value=(0, None)) as execute:
            work = Path(tmp).resolve()  # as run.main does, TMPDIR may be a symlink
            for rate in bench.RATES_MHZ:
                point = next(p for p in run.grid_points() if p.rate_mhz == rate and not p.c_load)
                run.write_request(work, run.grid_request(point), [point], "batch")
                grid = work / "decks" / f"{point.unit_id}.spice"
                original = grid.read_text()
                tran = next(line for line in original.splitlines() if line.startswith("tran "))
                self.assertEqual(tran.split()[-1], f"{point.ui / 32:.4e}")
                for step in (20, 10, 5, 4, 2):
                    with patch.object(sys, "argv", ["run.py", "--work", tmp, "crosscheck", point.unit_id,
                                                    "--max-step-ps", str(step)]):
                        self.assertEqual(run.main(), 0)
                    name = f"xcheck_{point.unit_id}_step{step}ps"
                    execute.assert_called_with(work, name, "local")
                    request = json.loads((work / f"{name}.request.json").read_text())
                    deck = work / request["decks"][0]["deck"]
                    refined = f"{tran.rsplit(' ', 1)[0]} {step * 1e-12:.4e}"
                    self.assertEqual(deck.read_text(), original.replace(tran, refined))
                    self.assertEqual(grid.read_text(), original)
            loaded = next(p for p in run.grid_points() if p.c_load)
            with self.assertRaisesRegex(SystemExit, "zero-load"):
                run.cmd_crosscheck(SimpleNamespace(work=work, unit=loaded.unit_id, max_step_ps=5))

    def test_deck_sets_the_point_and_names_no_host_path(self):
        point = bench.Point("ss", -40.0, 1.08, 3.465, rate_mhz=25.0, c_load=0.0,
                            bias="hi", duty="lo")
        deck = bench.compose(point)
        self.assertIn("cornerMOSlv.lib\" mos_ss", deck)
        self.assertIn("cornerMOShv.lib\" mos_ss", deck)
        self.assertIn(".temp -40", deck)
        self.assertIn("Vvdd vdd 0 1.08", deck)
        self.assertIn("Vavcc avcc 0 3.465", deck)
        self.assertNotIn("Cl0p", deck)            # zero load: no capacitor at all
        self.assertNotIn("/home/", deck)
        self.assertEqual(deck.count("$PDK_ROOT/ihp-sg13g2/"), 4)
        self.assertEqual(deck.count("Rt") - deck.count("Rtc"), 6)
        self.assertIn("Rt0p t0p tx0p 50", deck)
        self.assertIn("write pads.raw", deck)
        self.assertIn('echo "DONE" >> scalars.txt', deck)

    def test_loaded_deck_has_one_capacitor_per_pad(self):
        deck = bench.compose(bench.nominal())
        self.assertEqual(sum(line.startswith("Cl") for line in deck.splitlines()), 8)
        self.assertIn("Cl0p tx0p 0 1.5e-12", deck)


class Reduction(unittest.TestCase):
    def test_ideal_driver_reduces_to_its_own_figures(self):
        point = bench.nominal()
        figures = reduce.worst(measure(point))
        self.assertAlmostEqual(figures["e1_low_drop_min_v"], 0.5)
        self.assertAlmostEqual(figures["e1_high_err_max_v"], 0.0)
        self.assertAlmostEqual(figures["e1_diff_pp_min_v"], 1.0)
        self.assertAlmostEqual(figures["e2a_tr_max_s"], 90e-12, delta=1e-15)
        self.assertAlmostEqual(figures["e2b_tf_min_s"], 90e-12, delta=1e-15)
        self.assertAlmostEqual(figures["e3_skew_max_s"], 20e-12, delta=1e-15)
        self.assertAlmostEqual(figures["r2_duty_min"], 0.5)
        self.assertAlmostEqual(figures["p_total_w"], 1.2 * 0.001 + 3.3 * 0.0405)
        self.assertAlmostEqual(figures["p_on_die_w"], figures["p_total_w"] - 0.02)
        self.assertTrue(all(v == "met" for v in reduce.grade(point, figures).values()))

    def test_each_target_is_graded_missed_when_broken(self):
        point = bench.nominal()
        cases = {
            "E1_low": {"swing": 0.62}, "E1_high": {"droop": 0.02},
            "E2a_min": {"edge": 100e-12}, "E2b_max": {"edge": 1000e-12},
            "E3": {"skew": 210e-12},
        }
        for bound, change in cases.items():
            with self.subTest(bound=bound):
                figures = reduce.worst(measure(point, **change))
                self.assertEqual(reduce.grade(point, figures)[bound], "missed")

    def test_pad_peak_includes_overshoot_outside_settled_windows(self):
        point = bench.nominal(avcc=3.465)
        t = bench.bit_start(point, 60) + 300e-12 + 0.25 * point.ui
        spike = [(t - 1e-12, point.avcc), (t, 3.46723), (t + 1e-12, point.avcc)]
        figures = reduce.worst(measure(point, extra={"v(tx0n)": spike}))
        self.assertEqual(figures["pad_max_v"], 3.46723)
        self.assertEqual(figures["e1_high_err_max_v"], 0.0)
        table = record.stress_section([{"unit": point.unit_id, "status": "ok", **figures}])
        self.assertIn("3.46723 V", table[2])
        self.assertIn("S4 open", table[2])

    def test_median_is_weighted_by_time_including_flat_segments(self):
        # Uneven solver steps, with a spike that dominates the sample count.
        self.assertEqual(reduce.time_median([0, 6, 7, 8, 9, 10], [2, 2, 4, 5, 4, 3]), 2)
        self.assertAlmostEqual(reduce.time_median([0, 2, 10], [0, 4, 0]), 2)
        self.assertAlmostEqual(reduce.time_median([0, 1, 2, 10], [0, 1, 2, 10]), 5)

    def test_median_grades_a_window_whose_average_would_miss(self):
        point = bench.nominal()
        # Lane 0 is low at bit 60, with a triangular dip on its high pad.
        t = bench.bit_start(point, 60) + 300e-12 + point.ui / 2
        avcc = point.avcc
        pulse = [(t - 0.04 * point.ui, avcc), (t, avcc - 0.08), (t + 0.04 * point.ui, avcc)]
        figures = reduce.worst(measure(point, extra={"v(tx0n)": pulse}))
        self.assertAlmostEqual(figures["e1_high_err_min_v"], 0.0, places=10)
        self.assertAlmostEqual(figures["e1_high_err_min_cons_v"], -0.08, places=10)
        self.assertEqual(reduce.grade(point, figures)["E1_high"], "marginal")

    def test_differential_level_is_the_median_of_the_difference(self):
        point = bench.nominal()
        t = bench.bit_start(point, 60) + 300e-12 + point.ui / 2

        # Two disjoint pulses occupy 30% each. Only Vd moves for most of the window.
        def pulse(start, level, change):
            return [(t + (start + offset) * point.ui, level + delta) for offset, delta in
                    ((-0.001, 0), (0, change), (0.06, change), (0.061, 0))]

        extra = {"v(tx0p)": pulse(-0.08, 2.8, 0.005), "v(tx0n)": pulse(0.02, 3.3, -0.005)}
        raw = synthetic_raw(point, extra=extra)
        result = reduce.reduce_run(point, scalars(point), raw)
        for lanes in (result["lanes"], reference.figures(point, raw)):
            self.assertAlmostEqual(lanes["0"]["e1_diff_pp_min_v"], 0.995)
            self.assertAlmostEqual(lanes["0"]["e1_low_drop_min_v"], 0.5)
            self.assertAlmostEqual(lanes["0"]["e1_high_err_min_v"], 0)

    def test_different_worst_edges_on_clock_in_each_interval(self):
        point = bench.nominal()
        changes = {("c", 10): 500e-12, ("c", 50): 300e-12,
                   ("c", 15): 200e-12, ("c", 55): 400e-12}
        raw = synthetic_raw(point, edges=changes, skews={("c", 10): 180e-12})
        result = reduce.reduce_run(point, scalars(point), raw)
        for lanes in (result["lanes"], reference.figures(point, raw)):
            clock = lanes["c"]
            for key, ps in (("e2a_tf_max_s", 300), ("e2b_tf_max_s", 180),
                            ("e2a_tr_max_s", 120), ("e2b_tr_max_s", 240), ("e3_skew_max_s", 20)):
                self.assertAlmostEqual(clock[key], ps * 1e-12, delta=1e-15)

    def test_first_and_last_prbs_boundaries_are_graded(self):
        point = bench.nominal(prbs_periods=10)
        raw = synthetic_raw(point, skews={("2", 50): 400e-12, ("1", 1319): 350e-12},
                            edges={("2", 1319): 600e-12})
        result = reduce.reduce_run(point, scalars(point), raw)
        self.assertEqual(reduce.grade(point, reduce.worst(result))["E3"], "missed")
        for lanes in (result["lanes"], reference.figures(point, raw)):
            self.assertAlmostEqual(lanes["2"]["e3_skew_max_s"], 400e-12, delta=1e-15)
            self.assertAlmostEqual(lanes["1"]["e3_skew_max_s"], 350e-12, delta=1e-15)
            self.assertAlmostEqual(lanes["2"]["e2b_tf_max_s"], 360e-12, delta=1e-15)

    def test_prbs_thresholds_come_from_qualifying_prbs_levels(self):
        point = bench.nominal()
        # PRBS settled swing is smaller. A reference threshold would widen every edge.
        raw = synthetic_raw(point, reference_swing=0.55, swing=0.45, edge=300e-12, skew=0)
        result = reduce.reduce_run(point, scalars(point), raw)
        for lanes in (result["lanes"], reference.figures(point, raw)):
            for lane in bench.LANES:
                self.assertAlmostEqual(lanes[lane]["e1_low_drop_max_v"], 0.45)
                self.assertAlmostEqual(lanes[lane]["e2a_tr_min_s"], 180e-12, delta=1e-15)
                self.assertAlmostEqual(lanes[lane]["e2b_tf_max_s"], 180e-12, delta=1e-15)

    def test_zero_load_run_grades_only_the_lower_edge_bound(self):
        point = bench.nominal(c_load=0.0)
        self.assertEqual(sorted(reduce.grade(point, reduce.worst(measure(point)))),
                         ["E2a_min", "E2b_min"])

    def test_skew_limit_is_200ps_at_74mhz_and_0p15ui_at_25mhz(self):
        slow = bench.nominal(25.0)
        for skew, expected in ((590, "met"), (610, "missed")):
            figures = reduce.worst(measure(slow, skew=skew * 1e-12))
            self.assertEqual(reduce.grade(slow, figures)["E3"], expected)

    def test_unexpected_20ps_pulse_at_repeated_bit_is_an_error(self):
        point = bench.nominal()
        t = bench.bit_start(point, 60) + 300e-12
        glitch = [(t - 20e-12, 2.8), (t, 3.3), (t + 20e-12, 2.8)]
        with self.assertRaisesRegex(reduce.RunError, "lane 0 bit 60: unexpected crossing"):
            measure(point, extra={"v(tx0p)": glitch})

    def test_pulse_anywhere_in_the_final_prbs_bit_is_an_error(self):
        for periods, last in ((1, 176), (bench.POWER_PERIODS, 1319)):
            point = bench.nominal(prbs_periods=periods)
            bit = bench.lane_bits("0", periods)[last]
            high, low = point.avcc, point.avcc - 0.5
            start, width = bench.bit_start(point, last) + 300e-12, bench.bit_width(point, last)

            def pulses(fraction):
                t = start + fraction * width
                return {f"v(tx0{side})": [(t - 10e-12, level), (t, high + low - level),
                                          (t + 10e-12, level)]
                        for side, level in (("p", high if bit else low), ("n", low if bit else high))}

            for fraction in (0.32, 0.76, 0.97):
                with self.subTest(last=last, fraction=fraction), \
                        self.assertRaisesRegex(reduce.RunError, f"lane 0 bit {last}: "):
                    measure(point, extra=pulses(fraction))
            # The padding after the last bit is not part of the measurement.
            measure(point, extra=pulses(1.3))

    def test_recrossing_within_a_commanded_edge_is_an_error(self):
        point = bench.nominal()
        t = bench.bit_start(point, 50) + 300e-12
        recross = [(t - 20e-12, 3.3), (t + 20e-12, 2.8)]
        with self.assertRaisesRegex(reduce.RunError, "lane 2 bit 50: unexpected crossing"):
            measure(point, extra={"v(tx2p)": recross})

    def test_incomplete_runs_are_errors(self):
        point = bench.nominal()
        text, raw = scalars(point), synthetic_raw(point)
        broken = {
            "no end marker": text.replace("DONE\n", ""),
            "missing termination": text.replace("R pterm_0p 0.0025\n", ""),
            "missing bias": text.replace("R vbn 0.43\n", ""),
            "missing stress": text.replace("R tail_max_0 1.0\n", ""),
            "failed scalar": text.replace("R ivdd -0.001", "R ivdd -999"),
            "nonfinite": text.replace("R iavcc -0.0405", "R iavcc nan"),
            "overflow in power": text.replace("R iavcc -0.0405", "R iavcc -1e308"),
            "invalid threshold": text.replace("DONE", "T 0 nan 1 2 3 4 5\nDONE"),
            "duplicate": text.replace("DONE", "R ivdd 0.0\nDONE"),
        }
        for case, bad in broken.items():
            with self.subTest(case=case), self.assertRaises(reduce.RunError):
                reduce.reduce_run(point, bad, raw)
        for bad in (raw[:-1], raw[:-8] + struct.pack("<d", float("nan")),
                    raw.replace(b"v(tx0p)", b"v(tx1p)"), raw.replace(b"Binary:", b"ASCII:")):
            with self.assertRaises(reduce.RunError):
                reduce.reduce_run(point, text, bad)


class Reference(unittest.TestCase):
    def test_reference_recovers_known_levels_edges_and_skew(self):
        point = bench.nominal(25.0)
        raw = synthetic_raw(point, edge=400e-12, skew=60e-12, delay=250e-12)
        for lane, got in reference.figures(point, raw).items():
            with self.subTest(lane=lane):
                self.assertAlmostEqual(got["e1_low_drop_min_v"], 0.5)
                self.assertAlmostEqual(got["e1_high_err_max_v"], 0.0)
                self.assertAlmostEqual(got["e1_diff_pp_min_v"], 1.0)
                self.assertAlmostEqual(got["e3_skew_max_s"], 60e-12, delta=1e-15)
                self.assertAlmostEqual(got["delay_s"], 250e-12, delta=1e-15)
                for key in ("e2a_tr_min_s", "e2b_tf_max_s"):
                    self.assertAlmostEqual(got[key], 240e-12, delta=1e-15)

    def test_comparison_cannot_hide_errors_behind_combined_extrema(self):
        point = bench.nominal()
        raw = synthetic_raw(point, edges={("0", 10): 500e-12, ("0", 20): 600e-12})
        result = reduce.reduce_run(point, scalars(point), raw)
        result["lanes"]["0"]["e2b_tr_max_s"] += 7e-12
        result["lanes"]["0"]["e2a_tr_min_s"] += 4e-12
        diff = reference.compare(point, result, raw)
        self.assertAlmostEqual(diff["e2a_s"], 4e-12, delta=1e-15)
        self.assertAlmostEqual(diff["e2b_s"], 7e-12, delta=1e-15)


class Execution(unittest.TestCase):
    def setUp(self):
        printing = patch.object(run, "print", create=True)
        printing.start()
        self.addCleanup(printing.stop)

    def test_both_backends_require_the_executed_deck_netlist_and_success(self):
        for point in (run.grid_points()[0], bench.nominal()):
            request = f"nom_{point.unit_id}" if point.is_nom else run.grid_request(point)
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                unit = completed(work, point, request)
                get = partial(collect_one, work, point, request)

                row = get()
                self.assertEqual(row["status"], "ok")
                self.assertEqual(row["netlist_sha256"], run.sha256(run.DUT))
                self.assertEqual(row["pads_sha256"], run.sha256(unit / "pads.raw"))
                for section, field, bad in (
                        ("key", "includes", {bench.DUT_NETLIST: "wrong"}),
                        ("key", "deck_sha256", "old"),
                        ("result", "deck_sha256", "old"),
                        ("result", "status", "timeout"),
                        ("result", "exit_code", 1),
                        ("result", "timed_out", True),
                        ("result", "id", "another_unit"),
                        ("result", "missing_outputs", ["pads.raw"])):
                    with self.subTest(request=request, section=section, field=field):
                        path = unit / "unit.json"
                        original = path.read_text()
                        evidence = json.loads(original)
                        evidence[section][field] = bad
                        path.write_text(json.dumps(evidence))
                        row = get()
                        self.assertEqual(row["status"], "error")
                        self.assertNotIn("missed", row)
                        path.write_text(original)
                for path in (unit / "unit.json", unit / "pads.raw", unit / "scalars.txt",
                             unit.parent / "report.json", work / "decks" / bench.DUT_NETLIST,
                             work / "decks" / f"{point.unit_id}.spice"):
                    with self.subTest(request=request, path=path.name):
                        old = path.read_bytes()
                        path.write_bytes(b"stale")
                        # An unreadable fleet report names no job, so it answers no request.
                        unread = path.name == "report.json" and not point.is_nom
                        self.assertEqual(get()["status"], "missing" if unread else "error")
                        path.write_bytes(old)
                report = unit.parent / "report.json"
                data = json.loads(report.read_text())
                data["units"][0]["timed_out"] = True
                report.write_text(json.dumps(data))
                self.assertEqual(get()["status"], "error")

    def test_stdout_alone_never_supplies_a_result(self):
        point = bench.nominal()
        request = f"nom_{point.unit_id}"
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            unit = work / "out" / request / "001" / point.unit_id
            unit.mkdir(parents=True)
            (unit / "stdout.bin").write_text(scalars(point))
            self.assertEqual(collect_one(work, point, request)["status"], "error")

    def test_replan_and_failed_retry_preserve_but_isolate_old_results(self):
        point = bench.nominal()
        request = f"nom_{point.unit_id}"
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            completed(work, point, request)
            with self.assertRaises(SystemExit):
                run.cmd_plan(SimpleNamespace(work=work))
            with patch.object(run.subprocess, "run", return_value=SimpleNamespace(returncode=1)) as proc:
                code, attempt = run.execute(work, request, "local")
                self.assertEqual((code, attempt.name), (1, "002"))
                self.assertNotIn("--portable-paths", proc.call_args.args[0])
            self.assertEqual(collect_one(work, point, request)["status"], "missing")
            self.assertEqual(len(list((work / "out" / request / "001").glob("*/unit.json"))), 1)

    def test_batch_requests_stay_on_fleet_and_wait_for_capacity(self):
        receipt = SimpleNamespace(returncode=0, stdout='{"status": "submitted", "job_id": "job-a"}')
        refused = SimpleNamespace(returncode=1, stdout='{"error": {"code": "batch_no_capacity"}}')
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            with patch.object(run.subprocess, "run", return_value=receipt) as proc:
                self.assertEqual(run.launch(work, "one"), 0)
            args = proc.call_args.args[0]
            self.assertEqual(args[args.index("--backend") + 1], "batch")
            self.assertEqual(args[args.index("--wait-for-capacity") + 1], "600")
            self.assertEqual(run.load_jobs(work), {"one": "job-a"})
            with patch.object(run.subprocess, "run", return_value=refused):
                self.assertEqual(run.launch(work, "two"), 1)
            malformed = SimpleNamespace(returncode=0, stdout='{"status": "submitted", "job_id": "../bad"}')
            with patch.object(run.subprocess, "run", return_value=malformed):
                self.assertEqual(run.launch(work, "one"), 1)
            self.assertEqual(run.load_jobs(work), {"one": "job-a"})

    def test_an_empty_selection_launches_and_fetches_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            with patch.object(run, "write_request"):
                run.cmd_plan(SimpleNamespace(work=work))
            run.set_job(work, "f25_c0_bhi_dhi", "job-a")
            for command in ("submit", "fetch"):
                with self.subTest(command=command), patch.object(run.subprocess, "run") as proc, \
                        patch.object(sys, "stderr"):
                    with patch.object(sys, "argv", ["run.py", "--work", tmp, command, "--only"]), \
                            self.assertRaises(SystemExit) as refused:
                        run.main()
                    self.assertNotEqual(refused.exception.code, 0)
                    with self.assertRaises(SystemExit):
                        getattr(run, f"cmd_{command}")(
                            SimpleNamespace(work=work, only=[], jobs=None, max_in_flight=1))
                    proc.assert_not_called()

    def test_submit_keeps_launched_jobs_until_a_new_launch_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp, small_grid():
            work = Path(tmp)
            run.cmd_plan(SimpleNamespace(work=work))
            planned = json.loads((work / "manifest.json").read_text())["requests"]
            old = {name: f"old-{name}" for name in planned[:4]}
            (work / "jobs.json").write_text(json.dumps(old))
            tried, accept = [], False

            def klt(argv, **_):
                name = Path(argv[2]).name.removesuffix(".request.json")
                tried.append(name)
                if accept:
                    return SimpleNamespace(returncode=0, stdout=json.dumps(
                        {"status": "submitted", "job_id": f"new-{name}"}))
                return SimpleNamespace(returncode=5, stdout=json.dumps(
                    {"status": "error", "error": {"code": "batch_no_capacity"}}))

            def submit(only=None):
                tried.clear()
                return run.cmd_submit(SimpleNamespace(work=work, only=only, max_in_flight=1))

            with patch.object(run.subprocess, "run", side_effect=klt):
                # Every launch refused: only the requests without a job are tried.
                self.assertNotEqual(submit(), 0)
                self.assertEqual(tried, planned[4:])
                self.assertEqual(run.load_jobs(work), old)
                # A refused relaunch keeps the job it would have replaced.
                self.assertNotEqual(submit(planned[:1]), 0)
                self.assertEqual(tried, planned[:1])
                self.assertEqual(run.load_jobs(work), old)
                accept = True
                self.assertEqual(submit(planned[:1]), 0)
                self.assertEqual(run.load_jobs(work), {**old, planned[0]: f"new-{planned[0]}"})
                self.assertEqual(submit(), 0)
                self.assertEqual(tried, planned[4:])
                self.assertEqual(sorted(run.load_jobs(work)), planned)
                self.assertEqual(submit(), 0)
                self.assertEqual(tried, [])

    def test_submit_checks_all_selected_files_before_any_launch(self):
        with tempfile.TemporaryDirectory() as tmp, small_grid(), patch.object(run, "launch", return_value=0) as launch:
            work = Path(tmp)
            args = SimpleNamespace(work=work, only=None, max_in_flight=2)
            run.cmd_plan(args)
            requests = run.grid_requests()
            saved = {name: f"old-{name}" for name in sorted(requests)[:2]}
            run.save_jobs(work, saved)
            names = sorted(requests.keys() - saved.keys())
            last = names[-1]
            deck = work / "decks" / f"{requests[last][-1].deck_id}.spice"
            stale = work / "different.spice"
            stale.write_bytes(run.DUT.read_bytes() + b"* changed\n")
            with patch.object(run, "DUT", stale), self.assertRaisesRegex(SystemExit, "netlist"):
                run.cmd_submit(args)
            manifest = work / "manifest.json"
            original = manifest.read_bytes()
            edit(manifest, lambda m: m.update(dut_netlist_sha256=run.sha256(stale)))
            with self.assertRaisesRegex(SystemExit, "netlist"):
                run.cmd_submit(args)
            manifest.write_bytes(original)
            for path in (work / "decks" / bench.DUT_NETLIST, deck, work / f"{last}.request.json"):
                with self.subTest(file=path.name):
                    original = path.read_bytes()
                    path.write_bytes(b"changed")
                    for args.only in (None, [names[0], last]):
                        with self.assertRaises(SystemExit):
                            run.cmd_submit(args)
                    self.assertEqual(path.read_bytes(), b"changed")
                    path.write_bytes(original)
            deck.unlink()
            with self.assertRaises(SystemExit):
                run.cmd_submit(args)
            self.assertFalse(deck.exists())
            launch.assert_not_called()
            self.assertEqual(run.load_jobs(work), saved)
            # An unselected request needs no launch and is left alone.
            args.only = [names[0]]
            self.assertEqual(run.cmd_submit(args), 0)
            launch.assert_called_once_with(work, names[0])

    @contextmanager
    def pending_submit(self, work, only, *, expect_contention=True):
        """Pause a real submit process before it replaces jobs.json and probe contention."""
        ctx = multiprocessing.get_context("fork")
        ready, release = ctx.Event(), ctx.Event()
        save, flock = run.save_jobs, fcntl.flock

        def pause(work, jobs):
            ready.set()
            if not release.wait(10):
                raise TimeoutError("second process did not reach the ledger")
            save(work, jobs)

        def first():
            with patch.object(run, "save_jobs", pause):
                args = SimpleNamespace(work=work, only=only, max_in_flight=1)
                raise SystemExit(run.cmd_submit(args))

        def contend(fd, operation):
            # Probe the real lock so the test never has to guess a sleep duration.
            try:
                flock(fd, operation | fcntl.LOCK_NB)
            except BlockingIOError:
                release.set()
                flock(fd, operation)

        writer = ctx.Process(target=first)
        writer.start()
        try:
            self.assertTrue(ready.wait(10))
            with patch.object(fcntl, "flock", contend):
                yield
            self.assertEqual(release.is_set(), expect_contention)
        finally:
            release.set()
            writer.join(10)
        self.assertEqual(writer.exitcode, 0)

    def test_fetch_reads_published_jobs_while_submit_holds_writer_lock(self):
        with tempfile.TemporaryDirectory() as tmp, small_grid():
            work = Path(tmp)
            args = SimpleNamespace(work=work, only=None, jobs=None, max_in_flight=1)
            run.cmd_plan(args)
            a, b, *_ = json.loads((work / "manifest.json").read_text())["requests"]
            run.set_job(work, a, "ready")
            receipt = SimpleNamespace(returncode=0, stdout='{"status": "submitted", "job_id": "pending"}')
            with patch.object(run.subprocess, "run", return_value=receipt), \
                    self.pending_submit(work, [b], expect_contention=False), \
                    patch.object(run, "execute", return_value=(0, None)) as fetch:
                self.assertEqual(run.cmd_fetch(args), 0)
                fetch.assert_called_once_with(work, a, "batch", "--attach", "ready")
            self.assertEqual(run.load_jobs(work), {a: "ready", b: "pending"})

    def test_overlapping_submitters_and_imports_preserve_every_launch(self):
        def klt(argv, **_):
            name = Path(argv[2]).name.removesuffix(".request.json")
            with (work / "launches").open("a") as log:
                log.write(name + "\n")
            return SimpleNamespace(returncode=0, stdout=json.dumps(
                {"status": "submitted", "job_id": f"new-{name}"}))

        for mode in ("default", "disjoint", "import"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp, small_grid():
                work = Path(tmp)
                run.cmd_plan(SimpleNamespace(work=work))
                a, b, *others = json.loads((work / "manifest.json").read_text())["requests"]
                existing = {name: f"old-{name}" for name in others}
                if mode == "default":
                    existing[b] = "old-b"  # only a remains
                run.save_jobs(work, existing)
                first = None if mode == "default" else [a]
                second = None if mode == "default" else [b]
                args = SimpleNamespace(work=work, only=second, max_in_flight=1)
                with patch.object(run.subprocess, "run", klt), self.pending_submit(work, first):
                    if mode == "import":
                        args.jobs = work / "import.json"
                        args.jobs.write_text(json.dumps({b: f"new-{b}"}))
                        with patch.object(run, "execute", return_value=(0, None)):
                            self.assertEqual(run.cmd_fetch(args), 0)
                    else:
                        self.assertEqual(run.cmd_submit(args), 0)
                expected = {**existing, a: f"new-{a}"}
                if mode != "default":
                    expected[b] = f"new-{b}"
                self.assertEqual(run.load_jobs(work), expected)
                self.assertEqual((work / "launches").read_text().splitlines(),
                                 [a, b] if mode == "disjoint" else [a])

    def test_invalid_import_or_selection_never_updates_jobs_or_calls_klt(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(run.subprocess, "run") as proc:
            work = Path(tmp)
            with patch.object(run, "write_request"):
                run.cmd_plan(SimpleNamespace(work=work))
            a, b, c, *_ = json.loads((work / "manifest.json").read_text())["requests"]
            ledger, source = work / "jobs.json", work / "import.json"
            original = json.dumps({a: "accepted"})
            ledger.write_text(original)
            valid = json.dumps({b: "new"})
            invalid = ["{", "null", "[]", json.dumps({b: "new", "../other": "job"}),
                       json.dumps({b: "new", a: "stale"}), f'{{"{b}": "one", "{b}": "two"}}']
            invalid += [json.dumps({b: "new", c: bad}) for bad in
                        ("", " ", "two words", "../job", "--flag", None, 12, True, [], {})]
            for data, only in ([(text, None) for text in invalid] +
                               [(valid, selection) for selection in ([], [c], [b, b], ["other"])]):
                with self.subTest(data=data, only=only):
                    source.write_text(data)
                    with self.assertRaises(SystemExit):
                        run.cmd_fetch(SimpleNamespace(work=work, jobs=source, only=only, max_in_flight=1))
                    self.assertEqual(ledger.read_text(), original)
                    proc.assert_not_called()

    def test_corrupt_saved_jobs_cannot_select_requests(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(run.subprocess, "run") as proc:
            work = Path(tmp)
            with patch.object(run, "write_request"):
                run.cmd_plan(SimpleNamespace(work=work))
            for jobs in ({"../escape": "job"}, {"f25_c0_bhi_dhi": ""}):
                (work / "jobs.json").write_text(json.dumps(jobs))
                for command in (run.cmd_submit, run.cmd_fetch):
                    with self.subTest(command=command, jobs=jobs), self.assertRaises(SystemExit):
                        command(SimpleNamespace(work=work, only=None, jobs=None, max_in_flight=1))
                    proc.assert_not_called()

    def test_fetch_attaches_each_launched_job_once(self):
        name = "f25_c0_bhi_dhi"
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            with patch.object(run, "write_request"):
                run.cmd_plan(SimpleNamespace(work=work))
            jobs = work / "elsewhere.json"
            jobs.write_text(json.dumps({name: "job-a"}))
            args = SimpleNamespace(work=work, only=None, jobs=jobs, max_in_flight=1)

            def klt(argv, **_):
                report = {"units": [], "environment": {"remote": {"job_id": "job-a", "state": "done"}}}
                Path(argv[argv.index("--report-out") + 1]).write_text(json.dumps(report))
                return SimpleNamespace(returncode=0)

            with patch.object(run.subprocess, "run", side_effect=klt) as proc:
                self.assertEqual(run.cmd_fetch(args), 0)
                argv = proc.call_args.args[0]
                self.assertEqual(argv[argv.index("--attach") + 1], "job-a")
                self.assertEqual(run.cmd_fetch(args), 0)
                self.assertEqual(proc.call_count, 1)

    def test_a_wait_that_ends_before_the_job_is_attached_again(self):
        point = next(p for p in run.grid_points() if not p.c_load)
        request = run.grid_request(point)
        for state in ("running", "pending", "interrupted", None):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as tmp:
                work, attached, ended = Path(tmp), [], False

                def klt(argv, state=state, **_):
                    self.assertNotIn("--submit-only", argv)
                    attached.append(argv[argv.index("--attach") + 1])
                    out = Path(argv[argv.index("-o") + 1])
                    if ended:
                        completed(work, point, request, out=out)
                        return SimpleNamespace(returncode=0)
                    # klt's report when it stops polling: every unit errored, job state kept.
                    unit = {"id": point.unit_id, "status": "error", "error": {"code": "batch_poll_timeout"}}
                    (out / "report.json").write_text(json.dumps({
                        "backend": "batch", "status": "error", "units": [unit],
                        "environment": {"remote": {"job_id": "job-a", "state": state}}}))
                    return SimpleNamespace(returncode=4)

                args = SimpleNamespace(work=work, only=None, jobs=None, max_in_flight=1)
                with patch.object(run, "grid_points", return_value=[point]), \
                        patch.object(run.subprocess, "run", side_effect=klt):
                    run.cmd_plan(args)
                    run.set_job(work, request, "job-a")
                    self.assertNotEqual(run.cmd_fetch(args), 0)
                    self.assertEqual(collect_one(work, point, request)["status"], "missing")
                    ended = True
                    self.assertEqual(run.cmd_fetch(args), 0)
                    row = collect_one(work, point, request)
                    self.assertEqual((row["status"], row["attempt"]), ("ok", "002"))
                    self.assertEqual(run.cmd_fetch(args), 0)
                self.assertEqual(attached, ["job-a", "job-a"])
                self.assertEqual(run.load_jobs(work), {request: "job-a"})

    def test_a_failed_job_is_final_and_its_units_are_errors(self):
        point = run.grid_points()[0]
        request = run.grid_request(point)
        for state in ("failed", "timeout", "cancelled"):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                report = completed(work, point, request).parent / "report.json"
                edit(report, lambda d, s=state: (d["environment"]["remote"].update(state=s),
                                                 d["units"][0].update(status="error")))
                self.assertIn(request, run.attempts(work))
                self.assertEqual(collect_one(work, point, request)["status"], "error")

    def test_downloads_that_finish_together_are_both_published(self):
        """Job A and its replacement B both choose number 001 before either is renamed."""
        point = next(p for p in run.grid_points() if not p.c_load)
        request = run.grid_request(point)
        both, chosen, rename = threading.Barrier(2, timeout=10), threading.local(), Path.rename

        def together(path, target):
            if not getattr(chosen, "done", False):
                chosen.done = True
                numbers.append(Path(target).name)
                both.wait()
            return rename(path, target)

        def klt(argv, **_):
            completed(work, point, request, job_id=argv[argv.index("--attach") + 1],
                      out=Path(argv[argv.index("-o") + 1]))
            return SimpleNamespace(returncode=0)

        for saved in ("job-a", "job-b"):
            with self.subTest(saved=saved), tempfile.TemporaryDirectory() as tmp:
                work, numbers, codes = Path(tmp), [], []
                run.write_request(work, request, [point], "batch")
                run.set_job(work, request, saved)
                with patch.object(run.subprocess, "run", side_effect=klt), patch.object(Path, "rename", together):
                    threads = [threading.Thread(target=lambda j=job: codes.append(
                        run.execute(work, request, "batch", "--attach", j)[0])) for job in ("job-a", "job-b")]
                    for thread in threads:
                        thread.start()
                    for thread in threads:
                        thread.join(20)
                self.assertEqual((numbers, codes), (["001", "001"], [0, 0]))
                published = {n: run.read_attempt(work / "out" / request / n).job_id for n in ("001", "002")}
                self.assertEqual(sorted(published.values()), ["job-a", "job-b"])
                self.assertEqual(list((work / "staging").iterdir()), [])
                self.assertEqual(run.attempts(work)[request].job_id, saved)
                self.assertEqual(collect_one(work, point, request)["status"], "ok")

    def test_local_execution_isolates_and_preserves_system_startup(self):
        point = next(p for p in run.grid_points() if not p.c_load)
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            host = work / "spinit"
            host.write_text("option reltol=0.01\n")

            def klt(argv, *, env, **_):
                startup = Path(env["SPICE_SCRIPTS"]) / "spinit"
                self.assertEqual(startup.read_bytes(), bench.SPINIT.read_bytes())
                self.assertTrue(all(line.startswith("*") for line in startup.read_text().splitlines()))
                self.assertEqual(env["PDK_ROOT"], "test-pdk")
                return SimpleNamespace(returncode=0)

            with patch.dict(os.environ, SPICE_SCRIPTS=tmp, PDK_ROOT="test-pdk"), \
                    patch.object(run.subprocess, "run", side_effect=klt):
                for step in (None, 5):
                    run.cmd_crosscheck(SimpleNamespace(work=work, unit=point.unit_id, max_step_ps=step))
                    name = "xcheck_" + replace(point, max_step_ps=step).deck_id
                    stored = work / "out" / name / "001" / "spinit"
                    self.assertEqual(stored.read_bytes(), bench.SPINIT.read_bytes())
            self.assertEqual(host.read_text(), "option reltol=0.01\n")

    def test_legacy_or_changed_local_startup_is_unverified(self):
        point = bench.nominal()
        request = f"nom_{point.unit_id}"
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            unit = completed(work, point, request)
            get = partial(collect_one, work, point, request)
            self.assertEqual(get()["spinit_sha256"], run.sha256(bench.SPINIT))
            for path in (unit.parent / "spinit", unit / ".spiceinit"):
                with self.subTest(name=path.name):
                    original = path.read_bytes()
                    path.write_bytes(original + b"option reltol=0.01\n")
                    self.assertEqual(get()["status"], "error")
                    path.unlink()
                    self.assertEqual(get()["status"], "error")
                    path.write_bytes(original)

    def test_extra_executed_inputs_are_refused_even_with_clean_generated_init(self):
        point = next(p for p in run.grid_points() if not p.c_load)
        for request in (run.grid_request(point), f"xcheck_{point.deck_id}"):
            with self.subTest(request=request), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                unit = completed(work, point, request)
                get = partial(collect_one, work, point, request)
                good = get()
                self.assertEqual(good["status"], "ok")
                self.assertEqual("spinit_sha256" in good, request.startswith("xcheck_"))
                for key, row in (({}, {"a": "x"}), ({"b": "x"}, {}), (None, None),
                                 ({".spiceinit": "x"}, {".spiceinit": "x"})):
                    edit(unit / "unit.json", lambda d: d["key"].update(inputs=key))
                    edit(unit.parent / "report.json", lambda d: d["units"][0].update(input_sha256=row))
                    bad = get()
                    self.assertEqual(bad["status"], "error")
                    self.assertIn("inputs", bad["note"])
                    self.assertNotIn("e2a_tr_min_s", bad)

    def test_the_same_deck_under_other_ngspice_settings_is_never_graded(self):
        grid = next(p for p in run.grid_points() if not p.c_load)
        other = {**INIT, "source": "request", "lines": [*INIT["lines"], "option reltol=0.01"]}
        cases = {"extra option": other, "home file": {**INIT, "source": "home", "lines": None},
                 "no init file": {"source": "none", "lines": None, "sha256": None}, "unrecorded": None}
        for request, backend in ((run.grid_request(grid), "batch"), (f"xcheck_{grid.deck_id}", "local")):
            for case, init in cases.items():
                with self.subTest(backend=backend, case=case), tempfile.TemporaryDirectory() as tmp:
                    work = Path(tmp)
                    unit = completed(work, grid, request)
                    good = collect_one(work, grid, request)
                    self.assertEqual((good["status"], good["ngspice_init"]), ("ok", "set num_threads=1"))

                    def change(d, init=init):
                        host = d["environment"]
                        if backend == "batch":
                            host = host["remote"]["worker_environment"]
                        host["ngspice_init"] = init

                    deck = run.sha256(work / "decks" / f"{grid.deck_id}.spice")
                    edit(unit.parent / "report.json", change)
                    self.assertEqual(run.sha256(work / "decks" / f"{grid.deck_id}.spice"), deck)
                    row = collect_one(work, grid, request)
                    self.assertEqual(row["status"], "error")
                    self.assertIn("ngspice init settings", row["note"])
                    self.assertNotIn("e2a_tr_min_s", row)

    def test_record_refuses_a_step_control_that_ran_under_other_settings(self):
        """A UI/32 control with a looser solver tolerance must not sit beside a clean 5 ps check."""
        point = next(p for p in run.grid_points() if not p.c_load)
        fine = replace(point, max_step_ps=5)
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            with patch.object(run, "grid_points", return_value=[point]), \
                    patch.object(run, "nominal_points", return_value=[]), \
                    patch.object(record, "git", side_effect=lambda cmd, *_: "a" * 40 if cmd == "rev-parse" else ""):
                run.cmd_plan(SimpleNamespace(work=work))
                control = completed(work, point, f"xcheck_{point.deck_id}")
                completed(work, fine, f"xcheck_{fine.deck_id}")
                edit(control.parent / "report.json", lambda d: d["environment"].update(ngspice_init={
                    **INIT, "source": "request", "lines": [*INIT["lines"], "option reltol=0.01"]}))
                md = record.write_record(work, dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc), work / "records")
            self.assertIn(f"| `{point.unit_id}` | UI/32 | error |", md.read_text())
            self.assertIn(f"| `{point.unit_id}` | 5 ps | E2", md.read_text())
            rows = record.load_csv(md.with_suffix("") / "crosschecks.csv")
            self.assertEqual([(r["status"], r["ngspice_init"]) for r in rows],
                             [("error", ""), ("ok", "set num_threads=1")])
            local = json.loads((md.with_suffix("") / "fleet.json").read_text())["local"]
            self.assertEqual(local[f"xcheck_{point.deck_id}"]["ngspice_init"]["lines"][-1], "option reltol=0.01")

    def test_two_measurement_processes_return_the_same_tables(self):
        points = [p for p in run.grid_points() if p.cond_id == "f74p25_c0_blo_dlo"][:12]
        request = run.grid_request(points[0])
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for n, point in enumerate(points[:10]):  # the last two stay missing
                completed(work, point, request, edge=(60 + 10 * n) * 1e-12 / 0.6)
            (work / "out" / request / "001" / points[3].unit_id / "pads.raw").write_bytes(b"damaged")
            with patch.object(run, "grid_points", return_value=points), \
                    patch.object(run, "nominal_points", return_value=[]):
                chosen = run.attempts(work)
                tables = run.collect(work, chosen)
                self.assertEqual(run.collect(work, chosen, 2), tables)
            self.assertEqual([r["status"] for r in tables["points"]],
                             ["ok"] * 3 + ["error"] + ["ok"] * 6 + ["missing"] * 2)

    def test_a_retry_during_collection_cannot_mix_attempts(self):
        """Job A has one 90 ps unit and one 150 ps unit. Job B, published mid-read, has 60 ps."""
        points = [p for p in run.grid_points() if p.cond_id == "f74p25_c0_blo_dlo"][:2]
        request = run.grid_request(points[0])
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            completed(work, points[0], request, edge=90e-12 / 0.6)
            completed(work, points[1], request, edge=150e-12 / 0.6)
            real = run.collect_point

            def racing(*args):
                row = real(*args)
                if not (work / "out" / request / "002").exists():
                    for point in points:
                        completed(work, point, request, attempt="002", job_id="job-b", edge=60e-12 / 0.6)
                return row

            with patch.object(run, "grid_points", return_value=points), \
                    patch.object(run, "nominal_points", return_value=[]):
                chosen = run.attempts(work)
                with patch.object(run, "collect_point", side_effect=racing):
                    rows = run.collect(work, chosen)["points"]
                self.assertEqual([r["attempt"] for r in rows], ["001", "001"])
                self.assertEqual([round(r["e2b_tr_min_s"] * 1e12) for r in rows], [90, 150])
                self.assertEqual(record.fleet_summary(chosen, [request])[request]["job_id"], "job-a")
                after = run.attempts(work)
                rows = run.collect(work, after)["points"]
                self.assertEqual([r["missed"] for r in rows], ["E2a_min E2b_min"] * 2)
                self.assertEqual(record.fleet_summary(after, [request])[request]["job_id"], "job-b")

    def test_models_other_than_the_pinned_pdk_are_never_graded(self):
        point = run.grid_points()[0]
        request = run.grid_request(point)
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            path = completed(work, point, request).parent / "report.json"
            good = path.read_text()
            self.assertEqual(collect_one(work, point, request)["status"], "ok")

            def remote(data):
                return data["environment"]["remote"]

            def worker(data):
                return remote(data)["worker_environment"]

            cases = {
                "other release": lambda d: worker(d)["pdk"].update(
                    install={"version": "0.2.0"}, stamp_text="store:0.2.0", stamp_sha256="0" * 64),
                "stamp mismatch": lambda d: worker(d)["pdk_stamp_comparison"].update(status="mismatch"),
                "no verdict": lambda d: worker(d).pop("pdk_stamp_comparison"),
                "other stamp, no verdict possible": lambda d: (
                    worker(d)["pdk"].update(stamp_sha256="0" * 64),
                    worker(d)["pdk_stamp_comparison"].update(status="not_comparable")),
                "staged models": lambda d: worker(d)["pdk"].update(models_staged=True),
                "image scope": lambda d: worker(d)["pdk"].update(stamp_scope="image"),
                "no worker": lambda d: remote(d).pop("worker_environment"),
                "worker is a list": lambda d: remote(d).update(worker_environment=["x"]),
                "pdk is a list": lambda d: worker(d).update(pdk=["x"]),
                "install is text": lambda d: worker(d)["pdk"].update(install="0.3.0"),
                "remote is a list": lambda d: d["environment"].update(remote=["x"]),
                "environment is a list": lambda d: d.update(environment=["x"]),
                "files is a list": lambda d: d["units"][0].update(host_resolved_files=["x"]),
                "hashes is a list": lambda d: d["units"][0].update(
                    host_resolved_files={"complete": True, "sha256": ["x"]}),
                "missing model": lambda d: d["units"][0].update(
                    host_resolved_files={"complete": False, "sha256": {"a.lib": None}}),
                "other model bytes": lambda d: d["units"][0].update(host_resolved_files={
                    "complete": True, "sha256": {**MODEL_FILES["sha256"],
                                                 f"{bench.MODELS}/cornerMOSlv.lib": "0" * 64}}),
            }
            for case, damage in cases.items():
                with self.subTest(case=case):
                    data = json.loads(good)
                    damage(data)
                    path.write_text(json.dumps(data))
                    chosen = run.attempts(work)
                    row = run.collect_point(work, point, request, chosen.get(request))
                    named = case not in ("remote is a list", "environment is a list")
                    self.assertEqual(row["status"], "error" if named else "missing")
                    self.assertNotIn("missed", row)
                    record.fleet_summary(chosen, [request])
            path.write_text(good)
            edit(path, lambda d: worker(d).update(
                pdk_stamp_comparison={"status": "not_comparable", "reason": "scheme_differs"}))
            self.assertEqual(collect_one(work, point, request)["status"], "ok")
            # A newer runner lists its files in both records. They must be the pinned ones.
            completion = path.parent / point.unit_id / "unit.json"
            for files, status in ((MODEL_FILES, "ok"), (other_models(), "error"),
                                  ({**MODEL_FILES, "complete": False}, "error")):
                with self.subTest(files=files):
                    edit(path, lambda d, f=files: d["units"][0].update(host_resolved_files=f))
                    edit(completion, lambda d, f=files: d["result"].update(host_resolved_files=f))
                    self.assertEqual(collect_one(work, point, request)["status"], status)

    def test_local_runs_need_the_hashes_of_the_pinned_models(self):
        point = bench.nominal()
        request = f"nom_{point.unit_id}"
        cases = [(MODEL_FILES, "ok"), (None, "error"), ({**MODEL_FILES, "complete": False}, "error")]
        cases += [(other_models(name), "error") for name in ("cornerMOSlv.lib", "sg13g2_moslv_parm.lib")]
        for files, status in cases:
            with self.subTest(files=files), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                completed(work, point, request, files=files)
                self.assertEqual(collect_one(work, point, request)["status"], status)

    def test_a_report_from_another_run_of_the_same_deck_is_never_graded(self):
        for point in (bench.nominal(), run.grid_points()[0]):
            request = f"nom_{point.unit_id}" if point.is_nom else run.grid_request(point)
            with self.subTest(request=request), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                good = completed(work, point, request, skew=66e-12).parent / "report.json"
                swapped = completed(work, point, request, attempt="002", skew=84e-12,
                                    files=other_models()).parent / "report.json"
                swapped.write_bytes(good.read_bytes())
                chosen = run.attempts(work)[request]
                self.assertEqual(chosen.path.name, "002")
                row = run.collect_point(work, point, request, chosen)
                self.assertEqual(row["status"], "error")
                self.assertNotIn("e3_skew_max_s", row)
                self.assertIn("different executions", row["note"])

    def test_conflicting_evidence_between_report_and_completion_is_refused(self):
        def key(d):
            d["key"]["host_resolved"][0]["sha256"] = "0" * 64

        def result(d):
            d["result"]["host_resolved_files"] = other_models("sg13g2_moslv_parm.lib")

        def late_key(d):    # a fleet key that names a file the report does not list
            d["key"]["host_resolved"] = [{"target": DIRECT_MODELS[0], "sha256": "0" * 64}]

        row = "report.json"
        local = {
            "key models": ("unit.json", key),
            "result models": ("unit.json", result),
            "row models": (row, lambda d: d["units"][0].update(host_resolved_files=other_models())),
            "row outputs": (row, lambda d: d["units"][0]["output_sha256"].update({"pads.raw": "0" * 64})),
            "no row outputs": (row, lambda d: d["units"][0].update(output_sha256=None)),
            "row netlist": (row, lambda d: d["units"][0].update(include_sha256={bench.DUT_NETLIST: "0"})),
            "stdout only": (row, lambda d: d["units"][0].update(stdout_sha256="2" * 64)),
        }
        fleet = {
            "worker stamp": ("unit.json", lambda d: d["worker_pdk"].update(stamp_sha256="0" * 64)),
            "no worker stamp": ("unit.json", lambda d: d.pop("worker_pdk")),
            "fleet key models": ("unit.json", late_key),
            "fleet result models": ("unit.json", result),
            "fleet row outputs": local["row outputs"],
            "fleet stdout only": local["stdout only"],
        }
        for point, cases in ((bench.nominal(), local), (run.grid_points()[0], fleet)):
            request = f"nom_{point.unit_id}" if point.is_nom else run.grid_request(point)
            for case, (name, change) in cases.items():
                with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                    work = Path(tmp)
                    unit = completed(work, point, request)
                    self.assertEqual(collect_one(work, point, request)["status"], "ok")
                    edit((unit.parent if name == row else unit) / name, change)
                    self.assertEqual(collect_one(work, point, request)["status"], "error")

    def test_a_late_download_never_replaces_the_result_of_a_newer_job(self):
        """Job A's download stalls. Job B relaunches the request, misses E2 and lands first."""
        point = next(p for p in run.grid_points() if not p.c_load)
        request = run.grid_request(point)
        edges = {"job-a": 90e-12 / 0.6, "job-b": 60e-12 / 0.6}
        stalled, release = threading.Event(), threading.Event()

        def klt(argv, **_):
            if "--submit-only" in argv:
                return SimpleNamespace(returncode=0, stdout='{"status": "submitted", "job_id": "job-b"}')
            job = argv[argv.index("--attach") + 1]
            if job == "job-a":
                stalled.set()
                self.assertTrue(release.wait(10))
            completed(work, point, request, job_id=job, out=Path(argv[argv.index("-o") + 1]), edge=edges[job])
            return SimpleNamespace(returncode=0)

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            when = dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)

            def record_now():
                nonlocal when
                when += dt.timedelta(seconds=1)
                md = record.write_record(work, when, work / "records")
                row, = record.load_csv(md.with_suffix("") / "points.csv")
                grid = json.loads((md.with_suffix("") / "fleet.json").read_text())["grid"]
                return row, grid.get(request, {}).get("job_id")

            args = SimpleNamespace(work=work, only=None, jobs=None, max_in_flight=1)
            with patch.object(run, "grid_points", return_value=[point]), \
                    patch.object(run, "nominal_points", return_value=[]), \
                    patch.object(record, "git", side_effect=lambda cmd, *_: "a" * 40 if cmd == "rev-parse" else ""), \
                    patch.object(run.subprocess, "run", side_effect=klt):
                run.cmd_plan(args)
                run.set_job(work, request, "job-a")
                late = threading.Thread(target=run.cmd_fetch, args=(args,))
                late.start()
                try:
                    self.assertTrue(stalled.wait(10))
                    self.assertEqual(run.cmd_submit(SimpleNamespace(work=work, only=[request], max_in_flight=1)), 0)
                    self.assertEqual(run.cmd_fetch(args), 0)
                finally:
                    release.set()
                    late.join(10)
                names = [run.read_attempt(work / "out" / request / n).job_id for n in ("001", "002")]
                self.assertEqual(names, ["job-b", "job-a"])
                row, job = record_now()
                self.assertEqual((row["status"], row["attempt"], job), ("ok", "001", "job-b"))
                self.assertEqual(row["missed"], "E2a_min E2b_min")
                # Relaunched again: nothing on disk answers the saved job until it returns.
                run.set_job(work, request, "job-c")
                row, job = record_now()
                self.assertEqual((row["status"], job), ("missing", None))

    def test_record_refuses_uncommitted_model_pins_or_system_startup(self):
        for source in (run.MODEL_PINS_PATH, bench.SPINIT):
            with self.subTest(source=source.name), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(record, "REPO", Path(tmp)):
                repo = Path(tmp)
                pins = repo / source.relative_to(run.REPO)
                pins.parent.mkdir(parents=True)
                pins.write_bytes(source.read_bytes())
                record.git("init", "-q")
                record.git("add", str(pins))
                record.git("-c", "user.name=test", "-c", "user.email=test@example.org",
                           "commit", "--no-gpg-sign", "-qm", "pin models")
                work = repo / "work"
                work.mkdir()
                with patch.object(run, "write_request"):
                    run.cmd_plan(SimpleNamespace(work=work))
                pins.write_text("changed")
                with self.assertRaisesRegex(SystemExit, "uncommitted"):
                    record.write_record(work, dt.datetime.now(dt.timezone.utc), repo / "records")
                record.git("add", str(pins))
                with self.assertRaisesRegex(SystemExit, "uncommitted"):
                    record.write_record(work, dt.datetime.now(dt.timezone.utc), repo / "records")
                self.assertFalse((repo / "records").exists())

    def test_collect_identifies_the_fastest_verified_zero_load_unit_at_each_rate(self):
        def row(unit, rate, load=0, **override):
            return {"unit": unit, "rate_mhz": rate, "c_load_pf": load, "status": "ok",
                    "e2a_tr_min_s": 88e-12, "e2a_tf_min_s": 93e-12,
                    "e2b_tr_min_s": 90e-12, "e2b_tf_min_s": 89e-12, **override}

        tables = {"points": [row("slow", 25), row("fast", 25, e2b_tf_min_s=81e-12),
                             row("loaded", 25, 1.5, e2b_tf_min_s=72e-12),
                             row("other", 74.25), row("bad", 74.25, status="error", e2a_tf_min_s=1e-12)],
                  "crosschecks": [row("local", 25, e2b_tf_min_s=75e-12)]}
        with tempfile.TemporaryDirectory() as tmp, patch.object(run, "collect", return_value=tables), \
                patch.object(run, "print") as output:
            run.cmd_collect(SimpleNamespace(work=Path(tmp), workers=1))
            output.assert_any_call("25 MHz zero load (2/2 verified), fastest UI/32 edge E2(b) fall 81.00 ps at fast")
            output.assert_any_call("Zero-load units to recheck")
            output.assert_any_call("  slow for E2(a) rise, E2(a) fall, E2(b) rise")
            output.assert_any_call("  fast for E2(b) fall")
            output.assert_any_call("74.25 MHz zero load (1/2 verified), fastest UI/32 edge E2(a) rise 88.00 ps at other")

    def test_collect_lists_each_zero_load_limit_before_rounding(self):
        # The two PRBS rises print as 84.73 ps. The reference edges are
        # faster at high duty, even though the fastest edge is at low duty.
        def row(unit, ar, af, br, bf, **overrides):
            return {"unit": unit, "rate_mhz": 74.25, "c_load_pf": 0, "status": "ok",
                    "e2a_tr_min_s": ar * 1e-12, "e2a_tf_min_s": af * 1e-12,
                    "e2b_tr_min_s": br * 1e-12, "e2b_tf_min_s": bf * 1e-12, **overrides}

        tables = {"points": [row("hi", 88.67694, 88.29577, 84.73248, 85.38763),
                             row("lo", 88.67748, 88.29619, 84.73109, 85.37521),
                             row("bad", 75, 75, 75, 75, status="error"),
                             row("loaded", 76, 76, 76, 76, c_load_pf=1.5)],
                  "crosschecks": [row("local", 77, 77, 77, 77)]}
        with tempfile.TemporaryDirectory() as tmp, patch.object(run, "collect", return_value=tables), \
                patch.object(run, "print") as output:
            run.cmd_collect(SimpleNamespace(work=Path(tmp), workers=1))
            output.assert_any_call("Zero-load units to recheck (provisional)")
            checks = [args[0] for args, _ in output.call_args_list if args[0].startswith("  ")]
            self.assertEqual(checks, [
                "  hi for E2(a) rise, E2(a) fall",
                "  lo for E2(b) rise, E2(b) fall",
            ])

    def test_recheck_includes_the_other_duty_even_when_one_limits_every_bound(self):
        high = bench.Point("ff", 27, 1.32, 3.135, c_load=0, bias="hi", duty="hi")
        low = replace(high, duty="lo")
        edges = dict.fromkeys(run.EDGE_MINIMA, 85e-12)
        winner = dict(unit=high.unit_id, rate_mhz=high.rate_mhz, c_load_pf=0, status="ok", **edges)
        other = dict(winner, unit=low.unit_id, status="missing")
        rows = [winner, other]
        with tempfile.TemporaryDirectory() as tmp, patch.object(run, "collect", return_value={"points": rows}), \
                patch.object(run, "print") as output:
            def listed():
                output.reset_mock()
                run.cmd_collect(SimpleNamespace(work=Path(tmp), workers=1))
                return [args[0].split()[0] for args, _ in output.call_args_list if args[0].startswith("  ")]

            self.assertEqual(listed(), [high.unit_id, low.unit_id])
            output.assert_any_call("Zero-load units to recheck (provisional)")
            other.update(status="ok", e2b_tf_min_s=82e-12)
            self.assertEqual(listed(), [high.unit_id, low.unit_id])  # no duplicate when both limit

        def rise(*checks):
            return next(line for line in record.margin_table(rows, list(checks))
                        if line.startswith("| E2(a) `t_r` | 74.25 | 0 |"))

        fine = dict(winner, max_step_ps=5)
        peer = dict(other, max_step_ps=5)
        for unmatched in ([], [dict(peer, status="error")], [dict(peer, max_step_ps=4)],
                          [dict(peer, unit=replace(low, bias="lo").unit_id)]):
            with self.subTest(unmatched=unmatched):
                self.assertIn(f"5 ps **unchecked** for `{low.unit_id}`", rise(fine, *unmatched))
        self.assertIn(f"4 ps **unchecked** for `{high.unit_id}`", rise(fine, peer, dict(peer, max_step_ps=4)))
        self.assertNotIn("unchecked", rise(fine, peer))
        self.assertIn("limiting unit changed", rise(fine, dict(peer, e2a_tr_min_s=80e-12)))

    def test_record_matches_solver_checks_by_unit_phase_and_direction(self):
        point, other = [p for p in run.grid_points() if not p.c_load and p.rate_mhz == 25][:2]
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(run, "grid_points", return_value=[point, other]), \
                patch.object(run, "nominal_points", return_value=[]), \
                patch.object(record, "git", side_effect=lambda cmd, *_: "a" * 40 if cmd == "rev-parse" else ""):
            work = Path(tmp)
            run.cmd_plan(SimpleNamespace(work=work))
            completed(work, point, run.grid_request(point))
            # The second unit limits only the reference rise, and has no local check.
            completed(work, other, run.grid_request(other), edge=200e-12, edges={("c", 15): 140e-12})
            completed(work, point, f"xcheck_{point.unit_id}")
            for step, width in ((10, 135e-12), (5, 100e-12)):
                fine = replace(point, max_step_ps=step)
                completed(work, fine, f"xcheck_{fine.deck_id}", edges={("c", 60): width})
            when = dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)
            md = record.write_record(work, when, work / "records")
            summary = json.loads((md.with_suffix("") / "fleet.json").read_text())
            self.assertEqual(len(summary["reference_checks"]), 3)
            self.assertEqual(len(summary["fleet_crosschecks"]), 1)  # only the identical deck
            self.assertEqual(len(record.load_csv(md.with_suffix("") / "points.csv")), 2)
            local = record.load_csv(md.with_suffix("") / "crosschecks.csv")
            self.assertEqual([r["max_step_ps"] for r in local], ["", "10", "5"])
            self.assertEqual([r["missed"] for r in local], ["", "", "E2b_min"])
            text = md.read_text()
            self.assertIn("Fleet workers do not attest their system `spinit`", text)
            self.assertIn(f"crosscheck {point.unit_id} --max-step-ps 5", text)
            self.assertIn("| 5 ps | E2(b) fall | 60.00 ps | -15.00 ps | E2b_min |", text)

            def bound(phase, direction):
                return next(line for line in text.splitlines()
                            if line.startswith(f"| E2({phase}) `t_{direction}` | 25 | 0 |"))

            self.assertIn("**unchecked**", bound("a", "r"))
            self.assertIn("5 ps (90.00 ps, +15.00 ps)", bound("b", "r"))
            self.assertIn("10 ps (81.00 ps, +6.00 ps)", bound("b", "f"))
            self.assertIn("5 ps (60.00 ps, -15.00 ps **missed**)", bound("b", "f"))

            # A mislabeled coarse deck cannot answer a fine request or change the grid.
            (work / "decks" / f"{fine.deck_id}.spice").write_text(bench.compose(point))
            tables = run.collect(work, run.attempts(work))
            self.assertEqual([r["status"] for r in tables["points"]], ["ok", "ok"])
            self.assertEqual([r["status"] for r in tables["crosschecks"]], ["ok", "ok", "error"])
            margins = "\n".join(record.margin_table(tables["points"], tables["crosschecks"]))
            self.assertNotIn("60.00 ps", margins)
            self.assertIn("5 ps (**error**, no grade)", margins)
            self.assertIn("10 ps (81.00 ps, +6.00 ps)", margins)
            failed = tables["crosschecks"][-1]
            line = next(line for line in record.margin_table(tables["points"], [failed])
                        if line.startswith("| E2(b) `t_f` | 25 | 0 |"))
            self.assertIn("**unchecked**", line)

    def test_margin_table_flags_a_limiting_unit_that_changes_at_a_finer_step(self):
        point, other = [p for p in run.grid_points() if not p.c_load and p.rate_mhz == 25][:2]
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(run, "grid_points", return_value=[point, other]), \
                patch.object(run, "nominal_points", return_value=[]):
            work = Path(tmp)
            run.cmd_plan(SimpleNamespace(work=work))
            # `point` limits the PRBS fall at UI/32. At 5 ps `other` is faster, at 10 ps it is not.
            for unit, widths in ((point, {None: 140e-12, 10: 135e-12, 5: 134e-12}),
                                 (other, {None: 145e-12, 10: 138e-12, 5: 130e-12})):
                completed(work, unit, run.grid_request(unit), edges={("c", 60): widths[None]})
                for step in (10, 5):
                    fine = replace(unit, max_step_ps=step)
                    completed(work, fine, f"xcheck_{fine.deck_id}", edges={("c", 60): widths[step]})
            tables = run.collect(work, run.attempts(work))
            self.assertEqual({r["status"] for t in tables.values() for r in t}, {"ok"})

            def fall(local):
                return next(line for line in record.margin_table(tables["points"], local)
                            if line.startswith("| E2(b) `t_f` | 25 | 0 |"))

            line = fall(tables["crosschecks"])
            self.assertIn(f"| `{point.unit_id}` |", line)
            self.assertIn("5 ps (80.40 ps, +5.40 ps)", line)
            self.assertIn(f"**limiting unit changed** at 5 ps to `{other.unit_id}` (78.00 ps, +3.00 ps)", line)
            self.assertEqual(line.count("limiting unit changed"), 1)
            # Without the other unit's check, or when that check is unusable, nothing can be flagged.
            own = [r for r in tables["crosschecks"] if r["unit"] == point.unit_id]
            self.assertNotIn("limiting unit changed", fall(own))
            unusable = [r if r["unit"] == point.unit_id else {**r, "status": "error"}
                        for r in tables["crosschecks"]]
            self.assertNotIn("limiting unit changed", fall(unusable))

    def test_record_revalidates_the_execution_and_ignores_forged_csv(self):
        point, nom = run.grid_points()[0], bench.nominal()
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            when = dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)
            with patch.object(run, "grid_points", return_value=[point]), \
                    patch.object(run, "nominal_points", return_value=[nom]), \
                    patch.object(record, "git", side_effect=lambda cmd, *args: "a" * 40 if cmd == "rev-parse" else ""):
                run.cmd_plan(SimpleNamespace(work=work))
                grid = completed(work, point, run.grid_request(point))
                local = completed(work, nom, f"nom_{nom.unit_id}")
                run.cmd_collect(SimpleNamespace(work=work, workers=1))
                first = record.write_record(work, when, work / "records")
                self.assertIn("1 of 1 planned fleet units returned a verified result", first.read_text())
                self.assertIn("Fleet at 74.25 MHz", first.read_text())
                self.assertEqual(record.load_csv(first.with_suffix("") / "nominal.csv")[0]["unit"], nom.unit_id)
                when += dt.timedelta(seconds=1)
                (grid / "pads.raw").write_bytes(b"other waveform")
                (local / "unit.json").write_text("{}")
                report = json.loads((grid.parent / "report.json").read_text())
                report["units"][0]["host_resolved_files"] = ["x"]
                (grid.parent / "report.json").write_text(json.dumps(report))
                (work / "nominal.csv").write_text("unit,status\nstale,ok\n")
                md = record.write_record(work, when, work / "records", supersedes=first.stem)
                self.assertIn(f"Supersedes [{first.stem}]", md.read_text())
                for name in ("points", "nominal"):
                    rows = record.load_csv(md.with_suffix("") / f"{name}.csv")
                    self.assertEqual([row["status"] for row in rows], ["error"])
                    self.assertNotIn("missed", rows[0])
                self.assertIn("No verified fleet result", md.read_text())
                with self.assertRaises(SystemExit):
                    record.write_record(work, when, work / "records")


class Record(unittest.TestCase):
    """The record's tables account for every requested unit and hide no miss."""

    def rows(self):
        points = [p for p in run.grid_points() if p.cond_id == "f74p25_c1p5p_blo_dlo"]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            request = run.grid_request(points[0])
            completed(work, points[0], request)
            completed(work, points[1], request, swing=0.3)
            bad = scalars(points[2]).replace("R pterm_0p 0.0025\n", "")
            completed(work, points[2], request, text=bad)
            rows = [collect_one(work, point, run.grid_request(point)) for point in points]
            run.write_csv(work / "points.csv", rows)
            return points, record.load_csv(work / "points.csv")

    def test_every_requested_unit_is_counted_once(self):
        points, rows = self.rows()
        self.assertEqual([r["status"] for r in rows[:3]], ["ok", "ok", "error"])
        self.assertTrue(all(r["status"] == "missing" for r in rows[3:]))
        for key in ("E1_low", "E1_diff", "E2b_min", "E3", "R2_duty"):
            tally = record.counts(rows, key)
            self.assertEqual(sum(tally.values()), len(points))
            self.assertEqual(tally["no result"], len(points) - 2)
        table = record.condition_table(rows, {})
        self.assertIn("pterm_0p", rows[2]["note"])
        self.assertIn("| 27 | 2 | 1 | 24 | 1 |", table[2])
        self.assertEqual(int(rows[0]["averaged_bits"]), 1270)
        self.assertAlmostEqual(float(rows[0]["p_avcc_w"]), points[0].avcc * 0.0405)
        self.assertAlmostEqual(float(rows[0]["p_vdd1v2_w"]), points[0].vdd * 0.001)
        power = "\n".join(record.power_section([], rows))
        self.assertIn("over 127 characters", power)
        self.assertIn("p_termination_w", power)
        rows[0]["averaged_bits"] = "127"
        with self.assertRaises(ValueError):
            record.power_section([], rows)
        self.assertIn("no report returned", table[2])

    def test_a_missed_bound_is_printed_as_missed_with_its_worst_unit(self):
        points, rows = self.rows()
        self.assertEqual(record.counts(rows, "E1_low"),
                         {"met": 1, "marginal": 0, "missed": 1, "no result": 133})
        e1_low = record.bound_rows(rows, 74.25)[0]
        self.assertIn(f"min 300.0 mV (`{points[1].unit_id}`)", e1_low)
        self.assertTrue(e1_low.endswith("| 1 | 0 | 1 | 133 |"))
        breakdown = "\n".join(record.missed_breakdown(rows))
        self.assertIn("**E1_low missed** at 74.25 MHz, 1.5 pF: 1 units", breakdown)
        self.assertIn("**E1_diff missed**", breakdown)

    def test_margin_table_has_every_section_2_3_bound_and_its_limiting_unit(self):
        points, rows = self.rows()
        bounds = record.section_2_3_bounds()
        self.assertEqual({r: sum(b[0].startswith(r) for b in bounds) for r in ("E1", "E2", "E3")},
                         {"E1": 12, "E2": 24, "E3": 3})
        table = record.margin_table(rows)[2:]
        self.assertEqual(len(table), 39)
        low = next(line for line in table if "E1 low" in line and "≥ 400 mV" in line and "| 74.25 |" in line)
        self.assertIn(f"| 300.00 mV | -100.00 mV | `{points[1].unit_id}` | 2 of 135 |", low)
        high = next(line for line in table if "E1 low" in line and "≤ 600 mV" in line and "| 74.25 |" in line)
        self.assertIn(f"| 500.00 mV | 100.00 mV | `{points[0].unit_id}` | 2 of 135 |", high)
        self.assertTrue(all("no result | — | —" in line for line in table if "| 25 |" in line))

    def test_bounds_with_no_returned_unit_say_so(self):
        _, rows = self.rows()
        at_25 = record.bound_rows(rows, 25.0)
        self.assertTrue(all("no result" in line for line in at_25))
        zero_load = [line for line in record.bound_rows(rows, 74.25) if "| 0 |" in line[:90]]
        self.assertEqual(len(zero_load), 2)
        self.assertTrue(all("no result" in line for line in zero_load))

    def test_record_id_shape_rejects_paths(self):
        self.assertTrue(record.RECORD_ID_RE.match("20270101-084737-fd1ef71"))
        self.assertFalse(record.RECORD_ID_RE.match("../20270101-084737-fd1ef71"))


if __name__ == "__main__":
    unittest.main()
