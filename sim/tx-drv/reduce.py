"""Grade a verified pair of scalar measurements and pad waveforms."""
from __future__ import annotations

import math
from bisect import bisect_right
from itertools import pairwise
from statistics import fmean

import bench
from waveform import RunError, read_raw

TARGETS = {
    # proposed spec section 3 targets (not ratified limits)
    "e1_low_drop_v": (0.400, 0.600),       # AVCC - single-ended low
    "e1_high_err_v": (-0.010, 0.010),      # single-ended high - AVCC
    "e1_diff_pp_v": (0.800, 1.200),
    "e2_min_s": 75e-12,
    "e2_max_ui": 0.40,
    "e3_max_ui": 0.15,
    "e3_max_s_74": 200e-12,
    "r2_duty": (0.45, 0.55),
    "p1_max_w": 0.160,
}


def parse_scalars(point: bench.Point, text: str) -> dict[str, float]:
    lines = text.splitlines()
    if not lines or lines[0] != f"UNIT {point.unit_id}" or lines[-1] != "DONE":
        raise RunError("wrong unit or incomplete scalar measurements")
    required = {"ivdd", "iavcc", "irext", "ipin", "vcasc", "vbn", "vbl", "vrext"}
    required.update(f"pterm_{n}{s}" for n in bench.LANES for s in "pn")
    required.update(name for name, _, _ in bench.stress_probes())
    result = {}
    for line in lines[1:-1]:
        try:
            tag, name, number = line.split()
            value = float(number)
        except ValueError as exc:
            raise RunError(f"malformed scalar: {line[:80]}") from exc
        if tag != "R" or name not in required or not math.isfinite(value) or value == -999:
            raise RunError(f"invalid or duplicate measurement: {line[:80]}")
        required.remove(name)
        result[name] = value
    if required:
        raise RunError(f"missing measurements: {sorted(required)}")
    return result


def _window(time, wave, start, end):
    """Clip the piecewise-linear waveform, including both interpolated endpoints."""
    def at(i, t):
        x, y = time[i - 1], wave[i - 1]
        return y + (wave[i] - y) * ((t - x) / (time[i] - x))

    i, j = bisect_right(time, start), bisect_right(time, end)
    if not i or j >= len(time):
        raise RunError("measurement window outside transient")
    return [start, *time[i:j], end], [at(i, start), *wave[i:j], at(j, end)]


def time_median(times: list[float], values: list[float]) -> float:
    """Invert duration below a voltage on the piecewise-linear trace.

    Each sloping segment contributes uniform duration between its endpoints.
    A flat segment contributes its entire duration at a single voltage. Between
    consecutive voltage knots the cumulative duration is linear.
    """
    half = (times[-1] - times[0]) / 2
    segments = [(min(a, b), max(a, b), t1 - t0)
                for t0, t1, a, b in zip(times, times[1:], values, values[1:])]
    previous, elapsed = min(values), 0.0
    for v in sorted(set(values)):
        below = flat = 0.0
        for lo, hi, duration in segments:
            if lo == hi == v:
                flat += duration
            elif hi <= v:
                below += duration
            elif lo < v:
                below += duration * (v - lo) / (hi - lo)
        if below >= half:
            return previous + (v - previous) * (half - elapsed) / (below - elapsed)
        if below + flat >= half:
            return v
        previous, elapsed = v, below + flat
    raise RunError("cannot find median of settled window")


def _crossing(trace, threshold, before, after, where) -> float | None:
    """Require the commanded polarity and exactly one crossing per transition."""
    time, wave = trace
    if ((wave[0] > threshold) != before or (wave[-1] > threshold) != after):
        raise RunError(f"{where}: incorrect polarity or missing crossing")
    found = None
    for i, (a, b) in enumerate(pairwise(wave)):
        if (a > threshold) == (b > threshold):
            continue
        if before == after or found is not None:
            raise RunError(f"{where}: unexpected crossing")
        found = time[i] + (time[i + 1] - time[i]) * (threshold - a) / (b - a)
    return found


def _settled_levels(point, bits, starts, time, p, n):
    """Measure lane levels and retain the two sets of threshold references."""
    first, split, last = bench.FIRST_BIT, bench.LEVEL_REF_BITS, len(starts) - 1
    # (a) established plateaus. (b) Every E1 bit, including a change after a run.
    levels = {"a": [[], []], "b": [[], []]}
    high_err, low_drop, d_one, d_zero = [], [], [], []
    high_cons, low_cons, one_cons, zero_cons = [], [], [], []
    window = 0.0
    for k in range(first, last):
        if bits[k - 1] != bits[k - 2] or (k < split and bits[k] != bits[k - 1]):
            continue
        width = starts[k + 1] - starts[k]
        a, b = starts[k] + 0.4 * width, starts[k] + 0.6 * width
        tp, vp = _window(time, p, a, b)
        _, vn = _window(time, n, a, b)
        vd = [x - y for x, y in zip(vp, vn)]
        lp, ln, ld = (time_median(tp, wave) for wave in (vp, vn, vd))
        levels["a" if k < split else "b"][bits[k]].append((lp, ln, ld))
        if k < split:
            continue
        hi, lo = (lp, ln) if bits[k] else (ln, lp)
        high_err.append(hi - point.avcc)
        low_drop.append(point.avcc - lo)
        (d_one if bits[k] else d_zero).append(ld)
        # Keep the full window extrema as a separate settling diagnostic.
        high, low = (vp, vn) if bits[k] else (vn, vp)
        window = max(window, max(high) - min(high), max(low) - min(low))
        high_cons.extend((min(high) - point.avcc, max(high) - point.avcc))
        low_cons.extend((point.avcc - max(low), point.avcc - min(low)))
        (one_cons if bits[k] else zero_cons).append((min(vd), max(vd)))

    if any(not polarity for pair in levels.values() for polarity in pair):
        raise RunError("missing qualifying bits of both polarities")
    out = {
        "e1_high_err_min_v": min(high_err), "e1_high_err_max_v": max(high_err),
        "e1_low_drop_min_v": min(low_drop), "e1_low_drop_max_v": max(low_drop),
        "e1_diff_pp_min_v": min(d_one) - max(d_zero),
        "e1_diff_pp_max_v": max(d_one) - min(d_zero),
        "e1_high_err_min_cons_v": min(high_cons), "e1_high_err_max_cons_v": max(high_cons),
        "e1_low_drop_min_cons_v": min(low_cons), "e1_low_drop_max_cons_v": max(low_cons),
        "e1_diff_pp_min_cons_v": min(v[0] for v in one_cons) - max(v[1] for v in zero_cons),
        "e1_diff_pp_max_cons_v": max(v[1] for v in one_cons) - min(v[0] for v in zero_cons),
        "level_window_v": window,
    }
    return out, levels


def _lane(point, lane, time, waves):
    p, n = waves[f"v(tx{lane}p)"], waves[f"v(tx{lane}n)"]
    d = [a - b for a, b in zip(p, n)]
    bits = bench.lane_bits(lane, point.prbs_periods)
    first, split, last = bench.FIRST_BIT, bench.LEVEL_REF_BITS, bench.last_bit(point)
    ref = bench.bit_start(point, first)
    delay = _crossing(_window(time, d, ref - 0.3 * point.ui, ref + 0.9 * point.ui),
                      0.0, bits[first - 1], bits[first], f"lane {lane} delay") - ref
    starts = [bench.bit_start(point, k) + delay for k in range(last + 1)]
    out, levels = _settled_levels(point, bits, starts, time, p, n)
    out["delay_s"] = delay
    skews, clock = [], {}
    for group, start, end in (("a", first, split), ("b", split, last)):
        zeros, ones = levels[group]
        pl, nh, dlo = map(fmean, zip(*zeros))
        ph, nl, dhi = map(fmean, zip(*ones))
        if not (ph > pl and nh > nl and dlo < 0 < dhi and math.isfinite(dhi - dlo)):
            raise RunError(f"lane {lane}: invalid settled levels in E2({group})")
        if group == "b":
            out["threshold_ref_spread_v"] = max(
                abs(v - ref) for values, ref in ((ones, dhi), (zeros, dlo)) for _, _, v in values)
        edges = {"tr": [], "tf": []}
        # One window runs from mid-bit to mid-bit. The one after the last PRBS bit
        # holds the rest of that bit and stops before the padding, which repeats it.
        for k in range(start, end + (end == last)):
            before, after = bits[k - 1], bits[k]
            where = f"lane {lane} bit {min(k, last - 1)}"
            a = (starts[k - 1] + starts[k]) / 2
            b = (starts[k] + starts[k + 1]) / 2 if k < last else starts[last]
            diff = _window(time, d, a, b)
            cp = _crossing(_window(time, p, a, b), (pl + ph) / 2, before, after, where)
            cn = _crossing(_window(time, n, a, b), (nl + nh) / 2, 1 - before, 1 - after, where)
            c2, _, c8 = [_crossing(diff, dlo + f * (dhi - dlo), before, after, where)
                         for f in (0.2, 0.5, 0.8)]
            if lane == "c":
                zero = _crossing(diff, 0.0, before, after, where)
                if zero is not None:
                    clock[k] = zero
            if before == after:
                continue
            edges["tr" if after else "tf"].append(abs(c8 - c2))
            if group == "b":
                skews.append(abs(cp - cn))
        for name, durations in edges.items():
            out[f"e2{group}_{name}_min_s"] = min(durations)
            out[f"e2{group}_{name}_max_s"] = max(durations)
    out["e3_skew_max_s"] = max(skews)
    if lane == "c":
        duties = [(clock[k + 5] - t) / (clock[k + 10] - t)
                  for k, t in clock.items() if bits[k] and k + 10 in clock]
        out["r2_duty_min"], out["r2_duty_max"] = min(duties), max(duties)
    return out


def reduce_run(point: bench.Point, text: str, raw: bytes) -> dict:
    """Measure one complete transient. A failed measurement invalidates the unit."""
    r = parse_scalars(point, text)
    time, waves = read_raw(point, raw)
    try:
        result = {"lanes": {lane: _lane(point, lane, time, waves) for lane in bench.LANES}}
    except OverflowError as exc:
        raise RunError("overflow computing lane levels") from exc
    p_vdd = point.vdd * -r["ivdd"]
    p_avcc = point.avcc * -r["iavcc"]
    p_term = sum(r[f"pterm_{n}{s}"] for n in bench.LANES for s in "pn")
    result["power"] = {
        "p_vdd1v2_w": p_vdd, "p_avcc_w": p_avcc, "p_total_w": p_vdd + p_avcc,
        "p_termination_w": p_term, "p_on_die_w": p_vdd + p_avcc - p_term,
        "p_rext_external_w": r["irext"] * r["vrext"],
        "i_avcc_pin_a": r["ipin"], "i_ref_a": r["irext"],
        "averaged_bits": bench.PRBS_BITS * point.prbs_periods,
    }
    result["bias"] = {k: r[k] for k in ("vcasc", "vbn", "vbl", "vrext")}
    names = [name for name, _, _ in bench.stress_probes()]
    # The pad drain can overshoot AVCC between the settled-level windows.
    stress = {"pad_max_v": max(max(wave) for wave in waves.values())}
    for key in ("casc_vds", "casc_vgd", "mid_max", "gate_max", "tail_max"):
        stress[key + "_v"] = max(r[n] for n in names if n.startswith(key))
    for key in ("mid_min", "gate_min", "tail_min"):
        stress[key + "_v"] = min(r[n] for n in names if n.startswith(key))
    result["stress"] = stress
    for group in (*result["lanes"].values(), result["power"], result["bias"], stress):
        if not all(map(math.isfinite, group.values())):
            raise RunError("nonfinite reduced measurement")
    return result


def worst(result: dict) -> dict:
    """Per-run figures over all lanes, in the units the records print."""
    lanes = result["lanes"]
    out = {"r2_duty_min": lanes["c"]["r2_duty_min"], "r2_duty_max": lanes["c"]["r2_duty_max"]}
    for key in ("level_window_v", "threshold_ref_spread_v", "e3_skew_max_s"):
        out[key] = max(row[key] for row in lanes.values())
    for bound, pick in (("min", min), ("max", max)):
        for stem in ("low_drop", "high_err", "diff_pp"):
            for suffix in ("v", "cons_v"):
                key = f"e1_{stem}_{bound}_{suffix}"
                out[key] = pick(row[key] for row in lanes.values())
        for group in "ab":
            for edge in ("tr", "tf"):
                key = f"e2{group}_{edge}_{bound}_s"
                out[key] = pick(row[key] for row in lanes.values())
    out.update(result["power"])
    out.update(result["stress"])
    out.update(result["bias"])
    return out


def _two_sided(figures: dict, stem: str, limits: tuple[float, float]) -> str:
    lo, hi = limits
    if not (lo <= figures[f"{stem}_min_v"] and figures[f"{stem}_max_v"] <= hi):
        return "missed"
    if not (lo <= figures[f"{stem}_min_cons_v"] and figures[f"{stem}_max_cons_v"] <= hi):
        return "marginal"
    return "met"


def grade(point: bench.Point, figures: dict) -> dict:
    """Compare one run with the proposed targets: met, marginal or missed per bound.

    Bounds are graded in their own declared condition (spec section 2.3): the
    zero-load runs grade only the E2 lower bound.
    """
    t, ui = TARGETS, point.ui
    loaded = point.c_load > 0
    verdict = {}
    if loaded:
        verdict["E1_low"] = _two_sided(figures, "e1_low_drop", t["e1_low_drop_v"])
        verdict["E1_high"] = _two_sided(figures, "e1_high_err", t["e1_high_err_v"])
        verdict["E1_diff"] = _two_sided(figures, "e1_diff_pp", t["e1_diff_pp_v"])
        limit = t["e3_max_ui"] * ui
        if point.rate_mhz == 74.25:
            limit = min(limit, t["e3_max_s_74"])
        verdict["E3"] = "met" if figures["e3_skew_max_s"] <= limit else "missed"
        in_range = t["r2_duty"][0] <= figures["r2_duty_min"] and figures["r2_duty_max"] <= t["r2_duty"][1]
        verdict["R2_duty"] = "met" if in_range else "missed"
    for group in "ab":
        fastest = min(figures[f"e2{group}_tr_min_s"], figures[f"e2{group}_tf_min_s"])
        slowest = max(figures[f"e2{group}_tr_max_s"], figures[f"e2{group}_tf_max_s"])
        verdict[f"E2{group}_min"] = "met" if fastest >= t["e2_min_s"] else "missed"
        if loaded:
            verdict[f"E2{group}_max"] = "met" if slowest <= t["e2_max_ui"] * ui else "missed"
    return verdict
