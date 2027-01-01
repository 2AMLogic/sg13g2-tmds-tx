"""Independent check of the in-deck reduction, from the saved pad waveforms.

`bench.compose(point, raw=...)` makes the deck write the eight pad voltages on
the solver's own time points. This module reads that rawfile and recomputes
the section 3 figures with no shared code path through the deck's `.control`
block: settled levels are the true median of the central 20 % of each bit
(spec E1), thresholds come from those medians, and crossings are found by
linear interpolation between samples. `compare()` reports how far the two
implementations are apart.
"""
from __future__ import annotations

import bisect
import statistics
import struct
from pathlib import Path

import bench


def read_raw(path: Path) -> tuple[list[float], dict[str, list[float]]]:
    """Read an ngspice binary rawfile of real vectors: (time, {name: values})."""
    blob = path.read_bytes()
    marker = blob.index(b"Binary:\n")
    header = blob[:marker].decode("ascii", "replace").splitlines()
    n_vars = n_points = 0
    names: list[str] = []
    in_variables = False
    for line in header:
        if line.startswith("No. Variables:"):
            n_vars = int(line.split(":")[1])
        elif line.startswith("No. Points:"):
            n_points = int(line.split(":")[1])
        elif line.startswith("Variables:"):
            in_variables = True
        elif in_variables and line.strip():
            names.append(line.split()[1].lower())
    values = struct.unpack(f"<{n_vars * n_points}d", blob[marker + 8: marker + 8 + 8 * n_vars * n_points])
    columns = {name: list(values[i::n_vars]) for i, name in enumerate(names)}
    return columns.pop("time"), columns


def _value(time: list[float], wave: list[float], t: float) -> float:
    i = bisect.bisect_right(time, t)
    t0, t1 = time[i - 1], time[i]
    return wave[i - 1] + (wave[i] - wave[i - 1]) * (t - t0) / (t1 - t0)


def _window_median(time, wave, a: float, b: float) -> float:
    """Median of the waveform over [a, b], sampled uniformly in time."""
    steps = 201
    return statistics.median(_value(time, wave, a + (b - a) * i / (steps - 1)) for i in range(steps))


def _first_crossing(time, wave, level: float, a: float, b: float) -> float | None:
    i = bisect.bisect_left(time, a)
    previous_t, previous_v = a, _value(time, wave, a)
    while i < len(time) and time[i] <= b:
        t, v = time[i], wave[i]
        if (previous_v - level) * (v - level) <= 0 and previous_v != v:
            return previous_t + (t - previous_t) * (level - previous_v) / (v - previous_v)
        previous_t, previous_v = t, v
        i += 1
    return None


def figures(point: bench.Point, raw: Path) -> dict:
    """Per-lane figures recomputed from the waveform, keyed like reduce.reduce_run."""
    time, waves = read_raw(raw)
    ui, avcc = point.ui, point.avcc
    first, last = bench.FIRST_BIT, bench.last_bit(point)
    out = {}
    for lane in bench.LANES:
        p, n = waves[f"v(tx{lane}p)"], waves[f"v(tx{lane}n)"]
        d = [a - b for a, b in zip(p, n)]
        bits = bench.lane_bits(lane, point.prbs_periods)
        ref = next(k for k in range(first, len(bits)) if bits[k] != bits[k - 1])
        t_ref = bench.bit_start(point, ref)
        delay = _first_crossing(time, d, 0.0, t_ref - 0.3 * ui, t_ref + 0.9 * ui) - t_ref

        def level(wave, k):
            start, width = bench.bit_start(point, k) + delay, bench.bit_width(point, k)
            return _window_median(time, wave, start + 0.4 * width, start + 0.6 * width)

        high_err, low_drop, d_one, d_zero = [], [], [], []
        for k in range(first + 2, last):
            if bits[k - 1] != bits[k - 2]:
                continue
            lp, ln = level(p, k), level(n, k)
            hi, lo = (lp, ln) if bits[k] else (ln, lp)
            high_err.append(hi - avcc)
            low_drop.append(avcc - lo)
            (d_one if bits[k] else d_zero).append(lp - ln)
        ones = bench.settled_run_bits(bits, 1, point)
        zeros = bench.settled_run_bits(bits, 0, point)
        mean = statistics.fmean
        dhi, dlo = mean(level(d, k) for k in ones), mean(level(d, k) for k in zeros)
        thp = 0.5 * (mean(level(p, k) for k in ones) + mean(level(p, k) for k in zeros))
        thn = 0.5 * (mean(level(n, k) for k in ones) + mean(level(n, k) for k in zeros))
        edge_times, skews = [], []
        for k in range(first, last):
            if bits[k] == bits[k - 1]:
                continue
            start = bench.bit_start(point, k) + delay
            a, b = start - 0.45 * ui, start + 0.55 * ui
            c2 = _first_crossing(time, d, dlo + 0.2 * (dhi - dlo), a, b)
            c8 = _first_crossing(time, d, dlo + 0.8 * (dhi - dlo), a, b)
            edge_times.append(abs(c8 - c2))
            if lane == "c" or k > bench.LEVEL_REF_BITS:
                skews.append(abs(_first_crossing(time, p, thp, a, b) - _first_crossing(time, n, thn, a, b)))
        out[lane] = {
            "delay_s": delay,
            "e1_high_err_min_v": min(high_err), "e1_high_err_max_v": max(high_err),
            "e1_low_drop_min_v": min(low_drop), "e1_low_drop_max_v": max(low_drop),
            "e1_diff_pp_min_v": min(d_one) - max(d_zero),
            "e1_diff_pp_max_v": max(d_one) - min(d_zero),
            "edge_min_s": min(edge_times), "edge_max_s": max(edge_times),
            "e3_skew_max_s": max(skews),
        }
    return out


def compare(point: bench.Point, reduced: dict, raw: Path) -> dict:
    """Largest difference between the deck's reduction and this module, per quantity."""
    mine = figures(point, raw)
    worst = {"level_v": 0.0, "time_s": 0.0}
    for lane, ref in mine.items():
        deck = reduced["lanes"][lane]
        for key in ("e1_high_err_min_v", "e1_high_err_max_v", "e1_low_drop_min_v",
                    "e1_low_drop_max_v", "e1_diff_pp_min_v", "e1_diff_pp_max_v"):
            worst["level_v"] = max(worst["level_v"], abs(deck[key] - ref[key]))
        deck_edges = [deck[f"e2{g}_{n}_{m}_s"] for g in "ab" for n in ("tr", "tf")
                      for m in ("min", "max") if deck[f"e2{g}_{n}_{m}_s"] is not None]
        worst["time_s"] = max(
            worst["time_s"],
            abs(min(deck_edges) - ref["edge_min_s"]), abs(max(deck_edges) - ref["edge_max_s"]),
            abs(deck["e3_skew_max_s"] - ref["e3_skew_max_s"]),
            abs(deck["delay_s"] - ref["delay_s"]),
        )
    return worst
