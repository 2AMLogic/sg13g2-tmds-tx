"""Turn one bench run's text output into the section 3 figures.

Input is the ngspice stdout of a deck from `bench.compose`: `R` scalar lines,
one `D` (lane delay) and `T` (threshold reference levels) line per lane, an
`L` line per bit (mean, minimum and maximum of each pad over the central 20 %
of the bit) and an `E` line per bit boundary that carries a transition.

Settled level. Spec E1 takes the median of the central 20 % of the bit. The
deck reports that window's time average, minimum and maximum for each pad.
The figures graded here use the average; `reference.py` recomputes the NOM
runs with the true median from the saved waveforms, and the record states the
measured difference. The median also lies between the window minimum and
maximum, so every E1 figure is reported a second time from whichever extreme
is worse (`*_cons_v`). A bound that the average meets and the extreme does not
is graded `marginal`, never `met`: the median is not resolved there.
"""
from __future__ import annotations

import math

import bench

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


class RunError(ValueError):
    """The run did not produce a complete, finite set of measurements."""


def parse(text: str) -> dict:
    out = {"R": {}, "D": {}, "T": {}, "L": {}, "E": {}, "done": False}
    for line in text.splitlines():
        words = line.split()
        if not words:
            continue
        tag = words[0]
        try:
            if tag == "R" and len(words) == 3:
                out["R"][words[1]] = float(words[2])
            elif tag == "D" and len(words) == 3:
                out["D"][words[1]] = float(words[2])
            elif tag == "T" and len(words) == 8:
                out["T"][words[1]] = [float(x) for x in words[2:]]
            elif tag == "L" and len(words) == 9:
                out["L"][(words[1], int(float(words[2])))] = [float(x) for x in words[3:]]
            elif tag == "E" and len(words) == 9:
                out["E"][(words[1], int(float(words[2])))] = [float(x) for x in words[3:]]
            elif tag == "DONE":
                out["done"] = True
        except ValueError:
            continue
    return out


def _finite(values) -> bool:
    return all(math.isfinite(v) for v in values)


def reduce_run(point: bench.Point, text: str) -> dict:
    """All figures for one run. Raises RunError when the run is not usable."""
    data = parse(text)
    if not data["done"]:
        raise RunError("the deck did not reach its end (no convergence or killed)")
    first, last = bench.FIRST_BIT, bench.last_bit(point)
    ui, avcc = point.ui, point.avcc
    result: dict = {"lanes": {}}
    missing = [name for name in ("ivdd", "iavcc", "irext", "ipin") if name not in data["R"]]
    if missing or not _finite(data["R"].values()) or -999 in data["R"].values():
        raise RunError(f"scalar measurements missing or not finite: {missing}")

    for lane in bench.LANES:
        bits = bench.lane_bits(lane, point.prbs_periods)
        if lane not in data["D"] or lane not in data["T"]:
            raise RunError(f"lane {lane}: delay or reference levels missing")
        delay = data["D"][lane]
        if not (math.isfinite(delay) and -0.3 * ui < delay < 0.9 * ui):
            raise RunError(f"lane {lane}: reference edge not found")
        levels = {}
        for k in range(first, last):
            row = data["L"].get((lane, k))
            if row is None or not _finite(row):
                raise RunError(f"lane {lane}: level of bit {k} missing")
            levels[k] = row
        # E1: every bit that follows a run of at least two equal bits
        high_err, low_drop, d_one, d_zero, window = [], [], [], [], 0.0
        high_cons, low_cons, one_cons, zero_cons = [], [], [], []
        for k in range(first + 2, last):
            if bits[k - 1] != bits[k - 2]:
                continue
            ap, np_, xp, an, nn, xn = levels[k]
            window = max(window, xp - np_, xn - nn)
            hi, lo = ((ap, np_, xp), (an, nn, xn)) if bits[k] else ((an, nn, xn), (ap, np_, xp))
            high_err.append(hi[0] - avcc)
            low_drop.append(avcc - lo[0])
            high_cons += [hi[1] - avcc, hi[2] - avcc]
            low_cons += [avcc - lo[2], avcc - lo[1]]
            (d_one if bits[k] else d_zero).append(ap - an)
            (one_cons if bits[k] else zero_cons).append((np_ - xn, xp - nn))
        if not d_one or not d_zero:
            raise RunError(f"lane {lane}: no qualifying bits of both values")
        pp_min, pp_max = min(d_one) - max(d_zero), max(d_one) - min(d_zero)
        pp_min_cons = min(lo for lo, _ in one_cons) - max(hi for _, hi in zero_cons)
        pp_max_cons = max(hi for _, hi in one_cons) - min(lo for lo, _ in zero_cons)
        dlo, dhi = data["T"][lane][0], data["T"][lane][1]
        # how far any graded bit's differential level is from the threshold reference
        ref_spread = max(max(abs(v - dhi) for v in d_one), max(abs(v - dlo) for v in d_zero))
        # edges
        rise, fall, skew, glitch = {"a": [], "b": []}, {"a": [], "b": []}, [], 0.0
        crossings = {}
        for k in range(first, last):
            if bits[k] == bits[k - 1]:
                continue
            row = data["E"].get((lane, k))
            if row is None or not _finite(row) or min(row) < -0.5:
                raise RunError(f"lane {lane}: transition at bit {k} not measured")
            r2, r5, r8, rp, rn, rl = row
            group = "a" if (lane == "c" or k <= bench.LEVEL_REF_BITS) else "b"
            (rise if bits[k] else fall)[group].append(abs(r8 - r2))
            if lane == "c":      # the clock lane's pattern is both its (a) and (b) stimulus
                (rise if bits[k] else fall)["b"].append(abs(r8 - r2))
            if lane == "c" or k > bench.LEVEL_REF_BITS:
                skew.append(abs(rp - rn))
            glitch = max(glitch, abs(rl - r5))
            crossings[k] = bench.bit_start(point, k) + delay + r5
        lane_out = {
            "delay_s": delay,
            "e1_high_err_min_v": min(high_err), "e1_high_err_max_v": max(high_err),
            "e1_low_drop_min_v": min(low_drop), "e1_low_drop_max_v": max(low_drop),
            "e1_diff_pp_min_v": pp_min, "e1_diff_pp_max_v": pp_max,
            "e1_high_err_min_cons_v": min(high_cons), "e1_high_err_max_cons_v": max(high_cons),
            "e1_low_drop_min_cons_v": min(low_cons), "e1_low_drop_max_cons_v": max(low_cons),
            "e1_diff_pp_min_cons_v": pp_min_cons, "e1_diff_pp_max_cons_v": pp_max_cons,
            "level_window_v": window, "threshold_ref_spread_v": ref_spread,
            "e3_skew_max_s": max(skew), "recross_max_s": glitch,
        }
        for group in "ab":
            for name, values in (("tr", rise[group]), ("tf", fall[group])):
                lane_out[f"e2{group}_{name}_min_s"] = min(values) if values else None
                lane_out[f"e2{group}_{name}_max_s"] = max(values) if values else None
        if lane == "c":
            ups = sorted(t for k, t in crossings.items() if bits[k] == 1)
            downs = sorted(t for k, t in crossings.items() if bits[k] == 0)
            duties = []
            for up, nxt in zip(ups, ups[1:]):
                down = next((d for d in downs if up < d < nxt), None)
                if down is not None:
                    duties.append((down - up) / (nxt - up))
            if not duties:
                raise RunError("clock lane: no complete period")
            lane_out["r2_duty_min"], lane_out["r2_duty_max"] = min(duties), max(duties)
        result["lanes"][lane] = lane_out

    r = data["R"]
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
    stress = {}
    for key in ("casc_vds", "casc_vgd", "mid_max", "gate_max", "tail_max"):
        stress[key + "_v"] = max(r[n] for n in names if n.startswith(key))
    for key in ("mid_min", "gate_min", "tail_min"):
        stress[key + "_v"] = min(r[n] for n in names if n.startswith(key))
    result["stress"] = stress
    return result


def worst(result: dict) -> dict:
    """Per-run figures over all lanes, in the units the records print."""
    lanes = result["lanes"]
    data = [lanes[n] for n in ("0", "1", "2")]
    every = list(lanes.values())

    def span(key, rows, fn):
        values = [row[key] for row in rows if row.get(key) is not None]
        return fn(values) if values else None

    out = {
        "e1_low_drop_min_v": span("e1_low_drop_min_v", every, min),
        "e1_low_drop_max_v": span("e1_low_drop_max_v", every, max),
        "e1_high_err_min_v": span("e1_high_err_min_v", every, min),
        "e1_high_err_max_v": span("e1_high_err_max_v", every, max),
        "e1_diff_pp_min_v": span("e1_diff_pp_min_v", every, min),
        "e1_diff_pp_max_v": span("e1_diff_pp_max_v", every, max),
        "e1_low_drop_min_cons_v": span("e1_low_drop_min_cons_v", every, min),
        "e1_low_drop_max_cons_v": span("e1_low_drop_max_cons_v", every, max),
        "e1_high_err_min_cons_v": span("e1_high_err_min_cons_v", every, min),
        "e1_high_err_max_cons_v": span("e1_high_err_max_cons_v", every, max),
        "e1_diff_pp_min_cons_v": span("e1_diff_pp_min_cons_v", every, min),
        "e1_diff_pp_max_cons_v": span("e1_diff_pp_max_cons_v", every, max),
        "e3_skew_max_s": span("e3_skew_max_s", every, max),
        "r2_duty_min": lanes["c"]["r2_duty_min"], "r2_duty_max": lanes["c"]["r2_duty_max"],
        "level_window_v": span("level_window_v", every, max),
        "threshold_ref_spread_v": span("threshold_ref_spread_v", every, max),
        "recross_max_s": span("recross_max_s", every, max),
    }
    for group in "ab":
        for name in ("tr", "tf"):
            out[f"e2{group}_{name}_min_s"] = span(f"e2{group}_{name}_min_s", every, min)
            out[f"e2{group}_{name}_max_s"] = span(f"e2{group}_{name}_max_s", every, max)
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
