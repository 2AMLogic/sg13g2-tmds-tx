"""Checks on the tx-drv bench composer, its reduction and the independent reference."""

import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "sim" / "tx-drv"))

import bench  # noqa: E402
import record  # noqa: E402
import reduce  # noqa: E402
import reference  # noqa: E402
import run  # noqa: E402


def ideal_output(point, swing=0.5, edge=150e-12, skew=20e-12, delay=300e-12, droop=0.0):
    """stdout text an ideal driver would produce: trapezoid edges, flat levels."""
    lines = ["R ivdd -0.001", "R iavcc -0.0405", "R irext 0.00025", "R ipin 0.0005",
             "R vcasc 1.88", "R vbn 0.43", "R vbl 0.79", "R vrext 1.05"]
    lines += [f"R pterm_{n}{s} 0.0025" for n in bench.LANES for s in "pn"]
    lines += [f"R {name} 1.0" for name, _, _ in bench.stress_probes()]
    hi, lo = point.avcc, point.avcc - swing
    for lane in bench.LANES:
        bits = bench.lane_bits(lane, point.prbs_periods)
        lines.append(f"D {lane} {delay}")
        lines.append(f"T {lane} {-swing} {swing} {lo} {hi} {lo} {hi}")
        for k in range(bench.FIRST_BIT, bench.last_bit(point)):
            p, n = (hi - droop, lo) if bits[k] else (lo, hi - droop)
            lines.append(f"L {lane} {k} {p} {p} {p} {n} {n} {n}")
            if bits[k] != bits[k - 1]:
                # V_d crosses 20/50/80 % symmetrically about the boundary; V- lags V+
                lines.append(f"E {lane} {k} {-0.3 * edge} 0 {0.3 * edge} {-skew / 2} {skew / 2} 0")
    lines.append("DONE")
    return "\n".join(lines) + "\n"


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


class Grid(unittest.TestCase):
    def test_g135_is_the_full_factorial_and_holds_nom(self):
        points = bench.g135()
        self.assertEqual(len(points), 135)
        self.assertEqual(len(set(points)), 135)
        self.assertIn(("tt", 27.0, 1.20, 3.300), points)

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

    def test_loaded_deck_has_one_capacitor_per_pad(self):
        deck = bench.compose(bench.nominal())
        self.assertEqual(sum(line.startswith("Cl") for line in deck.splitlines()), 8)
        self.assertIn("Cl0p tx0p 0 1.5e-12", deck)


class Reduction(unittest.TestCase):
    def test_ideal_driver_reduces_to_its_own_figures(self):
        point = bench.nominal()
        figures = reduce.worst(reduce.reduce_run(point, ideal_output(point)))
        self.assertAlmostEqual(figures["e1_low_drop_min_v"], 0.5)
        self.assertAlmostEqual(figures["e1_high_err_max_v"], 0.0)
        self.assertAlmostEqual(figures["e1_diff_pp_min_v"], 1.0)
        self.assertAlmostEqual(figures["e2a_tr_max_s"], 0.6 * 150e-12)
        self.assertAlmostEqual(figures["e2b_tf_min_s"], 0.6 * 150e-12)
        self.assertAlmostEqual(figures["e3_skew_max_s"], 20e-12)
        self.assertAlmostEqual(figures["r2_duty_min"], 0.5)
        self.assertAlmostEqual(figures["p_total_w"], 1.2 * 0.001 + 3.3 * 0.0405)
        self.assertAlmostEqual(figures["p_on_die_w"], figures["p_total_w"] - 0.02)
        self.assertTrue(all(v == "met" for v in reduce.grade(point, figures).values()))

    def test_each_target_is_graded_missed_when_broken(self):
        point = bench.nominal()
        cases = {
            "E1_low": dict(swing=0.62), "E1_high": dict(droop=0.02),
            "E2a_min": dict(edge=100e-12), "E2b_max": dict(edge=1000e-12),
            "E3": dict(skew=210e-12),
        }
        for bound, change in cases.items():
            with self.subTest(bound=bound):
                figures = reduce.worst(reduce.reduce_run(point, ideal_output(point, **change)))
                self.assertEqual(reduce.grade(point, figures)[bound], "missed")

    def test_window_extreme_beyond_a_limit_is_marginal_not_met(self):
        point = bench.nominal()
        text = ideal_output(point)
        # widen one high-level window so its minimum is 12 mV low, average unchanged
        target = next(line for line in text.splitlines() if line.startswith("L 0 60 "))
        words = target.split()
        high = 3 if float(words[3]) > 3.0 else 6
        words[high + 1] = str(float(words[high]) - 0.012)
        figures = reduce.worst(reduce.reduce_run(point, text.replace(target, " ".join(words))))
        self.assertEqual(reduce.grade(point, figures)["E1_high"], "marginal")

    def test_zero_load_run_grades_only_the_lower_edge_bound(self):
        point = bench.nominal(c_load=0.0)
        verdict = reduce.grade(point, reduce.worst(reduce.reduce_run(point, ideal_output(point))))
        self.assertEqual(sorted(verdict), ["E2a_min", "E2b_min"])

    def test_skew_limit_is_200ps_at_74mhz_and_0p15ui_at_25mhz(self):
        slow = bench.nominal(25.0)
        figures = reduce.worst(reduce.reduce_run(slow, ideal_output(slow, skew=590e-12)))
        self.assertEqual(reduce.grade(slow, figures)["E3"], "met")
        figures = reduce.worst(reduce.reduce_run(slow, ideal_output(slow, skew=610e-12)))
        self.assertEqual(reduce.grade(slow, figures)["E3"], "missed")

    def test_incomplete_runs_are_errors(self):
        point = bench.nominal()
        text = ideal_output(point)
        broken = {
            "no end marker": text.replace("DONE\n", ""),
            "missing level": "\n".join(l for l in text.splitlines() if not l.startswith("L 1 70 ")),
            "missing edge": "\n".join(l for l in text.splitlines() if not l.startswith("E 2 ")),
            "failed crossing": text.replace("E c 15 ", "E c 15 -1.0 ", 1),
            "failed scalar": text.replace("R ivdd -0.001", "R ivdd -999"),
            "nonfinite": text.replace("R iavcc -0.0405", "R iavcc nan"),
        }
        for case, bad in broken.items():
            with self.subTest(case=case):
                with self.assertRaises(reduce.RunError):
                    reduce.reduce_run(point, bad)


class Reference(unittest.TestCase):
    """The waveform checker against a waveform with a known answer."""

    def synthetic_raw(self, point, path, swing, edge, skew, delay):
        hi, lo = point.avcc, point.avcc - swing
        step = point.ui / 400
        count = int(bench.t_stop(point) / step)
        time = [i * step for i in range(count)]
        names = ["time"] + [f"v(tx{n}{s})" for n in bench.LANES for s in "pn"]
        columns = [time]
        for lane in bench.LANES:
            bits = bench.lane_bits(lane, point.prbs_periods)
            starts = [bench.bit_start(point, k) + delay for k in range(len(bits))]

            def wave(shift, invert):
                out, k = [], 0
                for t in time:
                    while k + 1 < len(bits) and t >= starts[k + 1] + shift + edge / 2:
                        k += 1
                    value = float(bits[k])
                    if k + 1 < len(bits) and bits[k + 1] != bits[k]:
                        frac = (t - (starts[k + 1] + shift - edge / 2)) / edge
                        if frac > 0:
                            value = bits[k] + (bits[k + 1] - bits[k]) * min(frac, 1.0)
                    if invert:
                        value = 1.0 - value
                    out.append(lo + swing * value)
                return out

            columns += [wave(-skew / 2, False), wave(skew / 2, True)]
        header = ("Title: synthetic\nPlotname: Transient Analysis\nFlags: real\n"
                  f"No. Variables: {len(names)}\nNo. Points: {count}\nVariables:\n")
        header += "".join(f"\t{i}\t{name}\tvoltage\n" for i, name in enumerate(names))
        with open(path, "wb") as handle:
            handle.write(header.encode() + b"Binary:\n")
            for row in zip(*columns):
                handle.write(struct.pack(f"<{len(row)}d", *row))

    def test_reference_recovers_known_levels_edges_and_skew(self):
        point = bench.nominal(25.0)
        swing, edge, skew, delay = 0.5, 400e-12, 60e-12, 250e-12
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory) / "pads.raw"
            self.synthetic_raw(point, raw, swing, edge, skew, delay)
            lanes = reference.figures(point, raw)
        for lane, got in lanes.items():
            with self.subTest(lane=lane):
                self.assertAlmostEqual(got["e1_low_drop_min_v"], swing, places=6)
                self.assertAlmostEqual(got["e1_high_err_max_v"], 0.0, places=6)
                self.assertAlmostEqual(got["e1_diff_pp_min_v"], 2 * swing, places=6)
                self.assertAlmostEqual(got["e3_skew_max_s"], skew, delta=1e-12)
                self.assertAlmostEqual(got["delay_s"], delay, delta=1e-12)
                # V_d of two skewed trapezoids: 20-80 % spans 0.6 of (edge + skew)
                self.assertLess(abs(got["edge_max_s"] - 0.6 * (edge + skew)), 0.1 * edge)
                self.assertTrue(math.isfinite(got["edge_min_s"]))


class Record(unittest.TestCase):
    """The record's tables account for every requested unit and hide no miss."""

    def rows(self):
        points = [p for p in run.grid_points() if p.cond_id == "f74p25_c1p5p_blo_dlo"]
        outputs = {0: ideal_output(points[0]),
                   1: ideal_output(points[1], swing=0.3),                 # misses E1
                   2: ideal_output(points[2]).replace("DONE\n", "")}      # killed run
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for index, text in outputs.items():
                unit = run.unit_dir(work, points[index], points[index].cond_id)
                unit.mkdir(parents=True)
                (unit / "stdout.bin").write_text(text)
            rows = [run.collect_point(work, point, point.cond_id) for point in points]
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
        self.assertIn("| 135 | 2 | 1 | 132 | 1 |", table[2])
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
