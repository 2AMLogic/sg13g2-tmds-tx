"""Independent sampling check on the continuous-time pad measurement.

Only the waveform reader and stimulus are shared with the reducer. Resample
each window at 201 equally spaced times, take the sample median, and search
for each expected crossing independently by linear interpolation.
"""
from __future__ import annotations

import bisect
import statistics

import bench
from waveform import RunError, read_raw


def _value(time: list[float], wave: list[float], t: float) -> float:
    i = bisect.bisect_right(time, t)
    t0, t1 = time[i - 1], time[i]
    return wave[i - 1] + (wave[i] - wave[i - 1]) * (t - t0) / (t1 - t0)


def _window_median(time, wave, a: float, b: float) -> float:
    """Median of the waveform over [a, b], sampled uniformly in time."""
    steps = 201
    return statistics.median(_value(time, wave, a + (b - a) * i / (steps - 1)) for i in range(steps))


def _first_crossing(time, wave, level: float, a: float, b: float) -> float:
    i = bisect.bisect_left(time, a)
    previous_t, previous_v = a, _value(time, wave, a)
    while previous_t < b:
        t = min(time[i], b)
        v = wave[i] if t == time[i] else _value(time, wave, b)
        if (previous_v - level) * (v - level) <= 0 and previous_v != v:
            return previous_t + (t - previous_t) * (level - previous_v) / (v - previous_v)
        previous_t, previous_v = t, v
        i += 1
    raise RunError(f"reference: no crossing of {level} between {a} and {b}")


def figures(point: bench.Point, raw: bytes) -> dict:
    """Per-lane figures recomputed from the waveform, keyed like reduce.reduce_run."""
    time, waves = read_raw(point, raw)
    ui, avcc = point.ui, point.avcc
    first, split = bench.FIRST_BIT, bench.LEVEL_REF_BITS
    last = split + bench.PRBS_BITS * point.prbs_periods
    out = {}
    for lane in bench.LANES:
        p, n = waves[f"v(tx{lane}p)"], waves[f"v(tx{lane}n)"]
        d = [a - b for a, b in zip(p, n)]
        bits = bench.lane_bits(lane, point.prbs_periods)
        t_ref = bench.bit_start(point, first)
        delay = _first_crossing(time, d, 0.0, t_ref - 0.3 * ui, t_ref + 0.9 * ui) - t_ref

        def level(wave, k, delay=delay):
            start, width = bench.bit_start(point, k) + delay, bench.bit_width(point, k)
            return _window_median(time, wave, start + 0.4 * width, start + 0.6 * width)

        plateau = [k for k in range(first, split) if bits[k] == bits[k - 1] == bits[k - 2]]
        settled = [k for k in range(split, last) if bits[k - 1] == bits[k - 2]]
        lp = {k: level(p, k) for k in plateau + settled}
        ln = {k: level(n, k) for k in plateau + settled}
        ld = {k: level(d, k) for k in plateau + settled}
        high_err = [(lp[k] if bits[k] else ln[k]) - avcc for k in settled]
        low_drop = [avcc - (ln[k] if bits[k] else lp[k]) for k in settled]
        d_one = [ld[k] for k in settled if bits[k]]
        d_zero = [ld[k] for k in settled if not bits[k]]
        out[lane] = {
            "delay_s": delay,
            "e1_high_err_min_v": min(high_err), "e1_high_err_max_v": max(high_err),
            "e1_low_drop_min_v": min(low_drop), "e1_low_drop_max_v": max(low_drop),
            "e1_diff_pp_min_v": min(d_one) - max(d_zero),
            "e1_diff_pp_max_v": max(d_one) - min(d_zero),
        }
        skews = []
        for phase, ks, interval in (("a", plateau, range(first, split)),
                                    ("b", settled, range(split, last))):
            zeros, ones = [k for k in ks if not bits[k]], [k for k in ks if bits[k]]
            mean = statistics.fmean
            dlo = mean(ld[k] for k in zeros)
            dhi = mean(ld[k] for k in ones)
            thp = (mean(lp[k] for k in zeros) + mean(lp[k] for k in ones)) / 2
            thn = (mean(ln[k] for k in zeros) + mean(ln[k] for k in ones)) / 2
            edges = {"tr": [], "tf": []}
            for k in interval:
                if bits[k] == bits[k - 1]:
                    continue
                start = bench.bit_start(point, k) + delay
                a = start - bench.bit_width(point, k - 1) / 2
                b = start + bench.bit_width(point, k) / 2
                c2 = _first_crossing(time, d, dlo + 0.2 * (dhi - dlo), a, b)
                c8 = _first_crossing(time, d, dlo + 0.8 * (dhi - dlo), a, b)
                edges["tr" if bits[k] else "tf"].append(abs(c8 - c2))
                if phase == "b":
                    skews.append(abs(_first_crossing(time, p, thp, a, b)
                                     - _first_crossing(time, n, thn, a, b)))
            for direction, durations in edges.items():
                out[lane][f"e2{phase}_{direction}_min_s"] = min(durations)
                out[lane][f"e2{phase}_{direction}_max_s"] = max(durations)
        out[lane]["e3_skew_max_s"] = max(skews)
    return out


def compare(point: bench.Point, reduced: dict, raw: bytes) -> dict:
    """Compare matching extrema, keeping E2(a) and E2(b) differences separate."""
    worst = {"level_v": 0.0, "time_s": 0.0, "e2a_s": 0.0, "e2b_s": 0.0}
    for lane, ref in figures(point, raw).items():
        for key, value in ref.items():
            diff = abs(reduced["lanes"][lane][key] - value)
            quantity = "level_v" if key.endswith("_v") else "time_s"
            worst[quantity] = max(worst[quantity], diff)
            if key.startswith("e2"):
                phase = key[:3] + "_s"
                worst[phase] = max(worst[phase], diff)
    return worst
