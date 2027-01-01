"""Compose the four-lane TMDS output-path bench, one complete ngspice deck per point.

The deck holds the exported netlist of design/tmds_tx_drv.sch, the far-end
terminations and loads, ideal sources standing in for the RTL serializer
(`ser[1:0]`, `clk_half`) and a `.control` block that reduces the transient to
per-bit settled levels and per-edge crossing times. `reduce.py` turns those
tables into the E1, E2, E3 and R2-duty figures of spec section 3.

Model files are named through `$PDK_ROOT`, which `klt sim` resolves on the
host that runs the deck, so one deck runs unchanged locally and on the fleet.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

PDK_VARIANT = "ihp-sg13g2"
MODELS = "$PDK_ROOT/" + PDK_VARIANT + "/libs.tech/ngspice/models"
OSDI = "$PDK_ROOT/" + PDK_VARIANT + "/libs.tech/ngspice/osdi"
DUT_NETLIST = "tmds_tx_drv.spice"

# Spec section 2.1 axes.
PROCESSES = ("tt", "ff", "ss", "sf", "fs")
TEMPERATURES_C = (-40.0, 27.0, 125.0)
VDD1V2 = (1.08, 1.20, 1.32)
AVCC = (3.135, 3.300, 3.465)
RATES_MHZ = (74.25, 25.0)
C_LOADS_F = (1.5e-12, 0.0)

# Declared external conditions (design/README.md, "Declared externals").
VREF_NOM, VREF_TOL = 1.050, 0.015     # sg13g2-bandgap trimmed reference
REXT_NOM, REXT_TOL = 4200.0, 0.01     # external resistor on the REXT pin
DUTY_NOM, DUTY_TOL = 0.50, 0.03       # clk_half duty at the custom stage
BIAS = {
    "nom": (VREF_NOM, REXT_NOM),
    "lo": (VREF_NOM * (1 - VREF_TOL), REXT_NOM * (1 + REXT_TOL)),   # least current
    "hi": (VREF_NOM * (1 + VREF_TOL), REXT_NOM * (1 - REXT_TOL)),   # most current
}
DUTY = {"nom": DUTY_NOM, "lo": DUTY_NOM - DUTY_TOL, "hi": DUTY_NOM + DUTY_TOL}

LANES = ("0", "1", "2", "c")
R_TERM = 50.0
T_CK0 = 1.0e-9          # first rising edge of clk_half
T_CQ = 0.4e-9           # ser[1:0] changes this long after a rising edge
T_EDGE = 0.1e-9         # 0-100 % edge of the ideal clk_half and ser sources
LEVEL_REF_BITS = 50     # zeros, ones, zeros, ones, zeros: 10 UI each
PRBS_BITS = 127
PRBS_OFFSETS = {"0": 0, "1": 41, "2": 83}   # each data lane starts elsewhere
FIRST_BIT = 10          # bit 10 opens the first ones plateau


@dataclass(frozen=True)
class Point:
    """One G135 point and the declared conditions applied at it."""

    process: str
    temp_c: float
    vdd: float
    avcc: float
    rate_mhz: float = 74.25
    c_load: float = 1.5e-12
    bias: str = "nom"
    duty: str = "nom"
    prbs_periods: int = 1

    @property
    def is_nom(self) -> bool:
        return (self.process, self.temp_c, self.vdd, self.avcc) == ("tt", 27.0, 1.20, 3.300)

    @property
    def pvt_id(self) -> str:
        temp = f"m{abs(self.temp_c):g}" if self.temp_c < 0 else f"{self.temp_c:g}"
        return f"{self.process}_{temp}c_{self.vdd:.2f}v_{self.avcc:.3f}v"

    @property
    def cond_id(self) -> str:
        load = "c0" if self.c_load == 0 else f"c{self.c_load * 1e12:g}p".replace(".", "p")
        return f"f{self.rate_mhz:g}".replace(".", "p") + f"_{load}_b{self.bias}_d{self.duty}"

    @property
    def unit_id(self) -> str:
        tail = "" if self.prbs_periods == 1 else f"_x{self.prbs_periods}"
        return f"{self.pvt_id}_{self.cond_id}{tail}"

    @property
    def ui(self) -> float:
        return 1.0 / (10.0 * self.rate_mhz * 1e6)


def g135() -> list[tuple[str, float, float, float]]:
    """The 135 (process, temperature, VDD1V2, AVCC) points of spec section 2.1."""
    return [(p, t, v, a) for p in PROCESSES for t in TEMPERATURES_C
            for v in VDD1V2 for a in AVCC]


def prbs7(length: int, offset: int = 0) -> list[int]:
    """x^7 + x^6 + 1, period 127, starting `offset` bits into the sequence."""
    state, out = 0x7F, []
    for _ in range(offset + length):
        bit = ((state >> 6) ^ (state >> 5)) & 1
        state = ((state << 1) | bit) & 0x7F
        out.append(bit)
    return out[offset:]


def lane_bits(lane: str, prbs_periods: int = 1) -> list[int]:
    """Bits a lane sends, first bit first, padded to a whole number of words."""
    total = LEVEL_REF_BITS + PRBS_BITS * prbs_periods
    if lane == "c":
        # Forwarded-clock character 1111100000, bit 0 first: five low, five high.
        bits = [(k % 10) // 5 for k in range(total)]
    else:
        reference = [(k // 10) % 2 for k in range(LEVEL_REF_BITS)]
        bits = reference + prbs7(PRBS_BITS * prbs_periods, PRBS_OFFSETS[lane])
    tail = bits[-1]
    return bits + [tail] * (3 if total % 2 else 2)


def bit_start(point: Point, k: int) -> float:
    """Ideal start of bit k at the mux select edge, before the lane delay.

    Word n = bits (2n, 2n+1) is presented during clk_half cycle n and sent in
    cycle n + 1: the even bit while the clock is high, the odd bit while low.
    """
    period = 2.0 * point.ui
    start = T_CK0 + (k // 2 + 1) * period
    return start + (DUTY[point.duty] * period if k % 2 else 0.0)


def bit_width(point: Point, k: int) -> float:
    duty = DUTY[point.duty]
    return 2.0 * point.ui * ((1.0 - duty) if k % 2 else duty)


def _pwl(bits_for_word: list[int], point: Point) -> str:
    period, level, pairs = 2.0 * point.ui, 0, ["0 0"]
    for n, bit in enumerate(bits_for_word):
        if bit != level:
            t = T_CK0 + n * period + T_CQ
            pairs.append(f"{t:.6e} {level * point.vdd:g}")
            pairs.append(f"{t + T_EDGE:.6e} {bit * point.vdd:g}")
            level = bit
    return "PWL(" + " ".join(pairs) + ")"


def n_bits(point: Point) -> int:
    return len(lane_bits("0", point.prbs_periods))


def last_bit(point: Point) -> int:
    """One past the last bit the reduction reads."""
    return n_bits(point) - 3


def t_stop(point: Point) -> float:
    return bit_start(point, n_bits(point) - 1) + 0.5 * point.ui


def power_window(point: Point) -> tuple[float, float]:
    """Whole PRBS periods: bits LEVEL_REF_BITS .. LEVEL_REF_BITS + 127 * periods."""
    return (bit_start(point, LEVEL_REF_BITS),
            bit_start(point, LEVEL_REF_BITS + PRBS_BITS * point.prbs_periods))


def settled_run_bits(bits: list[int], value: int, point: Point) -> list[int]:
    """Bits of `value` that are at least the third of a run: threshold references."""
    return [k for k in range(FIRST_BIT, last_bit(point))
            if bits[k] == bits[k - 1] == bits[k - 2] == value][:6]


def stress_probes() -> list[tuple[str, str, str]]:
    """Peak monitors on the devices nearest the pads (characterization only)."""
    probes = []
    for n in LANES:
        x = f"xdut.xlane{n}"
        for s in "pn":
            probes += [
                (f"casc_vds_{n}{s}", "max", f"v(tx{n}{s})-v({x}.mid{s})"),
                (f"casc_vgd_{n}{s}", "max", f"v(tx{n}{s})-v(xdut.vcasc)"),
                (f"mid_max_{n}{s}", "max", f"v({x}.mid{s})"),
                (f"mid_min_{n}{s}", "min", f"v({x}.mid{s})"),
                (f"gate_max_{n}{s}", "max", f"v({x}.g{s})"),
                (f"gate_min_{n}{s}", "min", f"v({x}.g{s})"),
            ]
        probes += [(f"tail_min_{n}", "min", f"v({x}.tail)"),
                   (f"tail_max_{n}", "max", f"v({x}.tail)")]
    return probes


TMAX_UI_FRACTION = 1.0 / 32.0   # largest solver step, as a fraction of one UI


def max_step(point: Point) -> float:
    """Largest solver step. Edges are refined below it by the solver's own
    truncation-error control; sim/tx-drv/README.md records the convergence check."""
    return point.ui * TMAX_UI_FRACTION


def control_block(point: Point, raw: str | None = None) -> list[str]:
    """The reduction: lane delay, per-bit levels, per-boundary crossing times."""
    ui, period, duty = point.ui, 2.0 * point.ui, DUTY[point.duty]
    first, last = FIRST_BIT, last_bit(point)
    tmax = max_step(point)
    p0, p1 = power_window(point)
    window = f"from={p0:.6e} to={p1:.6e}"
    lines = [
        ".control",
        f"pre_osdi {OSDI}/psp103.osdi",
        f"pre_osdi {OSDI}/psp103_nqs.osdi",
        "set numdgt=9", "set noaskquit", "set num_threads=1",
        f"tran {ui / 50:.4e} {t_stop(point):.6e} 0 {tmax:.4e}",
    ]
    if raw:
        pads = " ".join(f"v(tx{n}{s})" for n in LANES for s in "pn")
        lines.append(f"write {raw} {pads}")
    lines += [
        f"let ui = {ui:.9e}", f"let per = {period:.9e}", f"let duty = {duty:.6f}",
        f"let t0 = {T_CK0 + period:.9e}",
    ]
    # power at the section 5 boundary, averaged over whole PRBS periods
    for name, source in (("ivdd", "vvdd"), ("iavcc", "vavcc"), ("irext", "vrx"), ("ipin", "vpin")):
        lines += ["let q = -999", f"meas tran q avg i({source}) {window}",
                  f"echo \"R {name} $&q\""]
    for n in LANES:
        for s in "pn":
            lines += [
                f"let pq = i(vt{n}{s}) * i(vt{n}{s}) * {R_TERM:g}",
                "let q = -999", f"meas tran q avg pq {window}",
                f"echo \"R pterm_{n}{s} $&q\"",
            ]
    for name, expr in (("vcasc", "v(xdut.vcasc)"), ("vbn", "v(xdut.vbn)"),
                       ("vbl", "v(xdut.vbl)"), ("vrext", "v(rext)")):
        lines += ["let q = -999", f"meas tran q avg {expr} {window}",
                  f"echo \"R {name} $&q\""]
    w0 = bit_start(point, first)
    for name, kind, expr in stress_probes():
        lines += [f"let pq = {expr}", "let q = -999",
                  f"meas tran q {kind} pq from={w0:.6e} to={t_stop(point):.6e}",
                  f"echo \"R {name} $&q\""]
    for n in LANES:
        bits = lane_bits(n, point.prbs_periods)
        ref_edge = next(k for k in range(first, len(bits)) if bits[k] != bits[k - 1])
        t_ref = bit_start(point, ref_edge)
        lines += [
            f"let vd = v(tx{n}p) - v(tx{n}n)",
            "let tx = -1",
            f"meas tran tx when vd=0 cross=1 from={t_ref - 0.3 * ui:.6e} to={t_ref + 0.9 * ui:.6e}",
            f"let td = tx - {t_ref:.9e}",
            f"echo \"D {n} $&td\"",
            f"let k = {first}",
            f"while k < {last}",
            "  let odd = k - 2 * floor(k / 2)",
            "  let ts = t0 + floor(k / 2) * per + odd * duty * per + td",
            "  let w = (1 - odd) * duty * per + odd * (1 - duty) * per",
            "  let ta = ts + 0.4 * w",
            "  let tb = ts + 0.6 * w",
        ]
        for s in "pn":
            lines += [
                f"  meas tran a{s} avg v(tx{n}{s}) from=$&ta to=$&tb",
                f"  meas tran n{s} min v(tx{n}{s}) from=$&ta to=$&tb",
                f"  meas tran x{s} max v(tx{n}{s}) from=$&ta to=$&tb",
            ]
        lines += [
            f"  echo \"L {n} $&k $&ap $&np $&xp $&an $&nn $&xn\"",
            "  let k = k + 1",
            "end",
        ]

        def mean_of(signal: str, ks: list[int], name: str) -> list[str]:
            out = [f"let {name} = 0"]
            for k in ks:
                start, width = bit_start(point, k), bit_width(point, k)
                out += [
                    f"let ta = {start + 0.4 * width:.9e} + td",
                    f"let tb = {start + 0.6 * width:.9e} + td",
                    f"meas tran q avg {signal} from=$&ta to=$&tb",
                    f"let {name} = {name} + q / {len(ks)}",
                ]
            return out

        ones = settled_run_bits(bits, 1, point)
        zeros = settled_run_bits(bits, 0, point)
        lines += mean_of("vd", ones, "dhi") + mean_of("vd", zeros, "dlo")
        lines += mean_of(f"v(tx{n}p)", ones, "php") + mean_of(f"v(tx{n}p)", zeros, "plp")
        lines += mean_of(f"v(tx{n}n)", zeros, "phn") + mean_of(f"v(tx{n}n)", ones, "pln")
        lines += [
            "let th2 = dlo + 0.2 * (dhi - dlo)", "let th5 = dlo + 0.5 * (dhi - dlo)",
            "let th8 = dlo + 0.8 * (dhi - dlo)",
            "let thp = 0.5 * (php + plp)", "let thn = 0.5 * (phn + pln)",
            f"echo \"T {n} $&dlo $&dhi $&plp $&php $&pln $&phn\"",
            f"let k = {first}",
            f"while k < {last}",
            "  let odd = k - 2 * floor(k / 2)",
            "  let ts = t0 + floor(k / 2) * per + odd * duty * per + td",
            "  let ta = ts - 0.45 * ui",
            "  let tb = ts + 0.55 * ui",
            "  let c2 = -1", "  let c5 = -1", "  let c8 = -1", "  let cp = -1", "  let cn = -1",
            "  let cl = -1",
            "  meas tran c5 when vd=$&th5 cross=1 from=$&ta to=$&tb",
            "  if c5 > 0",
            "    meas tran cl when vd=$&th5 cross=last from=$&ta to=$&tb",
            "    meas tran c2 when vd=$&th2 cross=1 from=$&ta to=$&tb",
            "    meas tran c8 when vd=$&th8 cross=1 from=$&ta to=$&tb",
            f"    meas tran cp when v(tx{n}p)=$&thp cross=1 from=$&ta to=$&tb",
            f"    meas tran cn when v(tx{n}n)=$&thn cross=1 from=$&ta to=$&tb",
            # times are echoed relative to the bit boundary: echo keeps six digits
            "    let r2 = c2 - ts", "    let r5 = c5 - ts", "    let r8 = c8 - ts",
            "    let rp = cp - ts", "    let rn = cn - ts", "    let rl = cl - ts",
            f"    echo \"E {n} $&k $&r2 $&r5 $&r8 $&rp $&rn $&rl\"",
            "  end",
            "  let k = k + 1",
            "end",
        ]
    lines += ["echo \"DONE\"", ".endc"]
    return lines


def compose(point: Point, raw: str | None = None) -> str:
    """The complete deck for one point. Its first line is the SPICE title."""
    vref, rext = BIAS[point.bias]
    period, duty = 2.0 * point.ui, DUTY[point.duty]
    high = duty * period - T_EDGE
    out = [
        f"* tx-drv bench {point.unit_id} -- GENERATED by sim/tx-drv/bench.py, do not edit",
        f".lib \"{MODELS}/cornerMOSlv.lib\" mos_{point.process}",
        f".lib \"{MODELS}/cornerMOShv.lib\" mos_{point.process}",
        f".temp {point.temp_c:g}",
        f".include \"{DUT_NETLIST}\"",
        f"Vvdd vdd 0 {point.vdd:g}",
        f"Vavcc avcc 0 {point.avcc:g}",
        "Vpin avcc avcc_pin 0",
        f"Vref vref 0 {vref:.6g}",
        "Vrx rext rext_x 0",
        f"Rext rext_x 0 {rext:.6g}",
        f"Vck ck 0 PULSE(0 {point.vdd:g} {T_CK0 - T_EDGE / 2:.6e} {T_EDGE:g} {T_EDGE:g} "
        f"{high:.6e} {period:.9e})",
    ]
    for n in LANES:
        bits = lane_bits(n, point.prbs_periods)
        out.append(f"Vd0_{n} d0_{n} 0 {_pwl(bits[0::2], point)}")
        out.append(f"Vd1_{n} d1_{n} 0 {_pwl(bits[1::2], point)}")
        for s in "pn":
            out.append(f"Vt{n}{s} avcc t{n}{s} 0")
            out.append(f"Rt{n}{s} t{n}{s} tx{n}{s} {R_TERM:g}")
            if point.c_load:
                out.append(f"Cl{n}{s} tx{n}{s} 0 {point.c_load:g}")
    pins = "ck " + " ".join(f"d0_{n} d1_{n}" for n in LANES)
    pads = " ".join(f"tx{n}p tx{n}n" for n in LANES)
    out.append(f"Xdut {pins} vref rext avcc_pin vdd 0 {pads} tmds_tx_drv")
    out += control_block(point, raw)
    out += [".end", ""]
    return "\n".join(out)


def nominal(rate_mhz: float = 74.25, **changes) -> Point:
    return replace(Point("tt", 27.0, 1.20, 3.300, rate_mhz=rate_mhz), **changes)
