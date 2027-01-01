#!/usr/bin/env python3
"""Generate the xschem schematics of the TMDS output path.

The three cells are label-connected (every terminal carries a net label, no
drawn wires), so the device list below is the single source of the sizes:

    tmds_lane     final 2:1 serializer stage, pre-driver and output stage
    tmds_bias     cascode-gate network, V-to-I and tail reference
    tmds_tx_drv   three data lanes, the clock lane and the bias cell

Run from the repository root; it rewrites design/*.sch and design/*.sym.
The SPICE netlists under design/netlist/ are exported from these files with
`klt netlist` (see design/README.md), not written by this script.
"""
from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent
HEADER = "v {xschem version=3.4.7 file_version=1.2}\nG {}\nK {}\nV {}\nS {}\nE {}\n"
MODELS = {
    "nl": ("sg13_lv_nmos", "0.13u"), "pl": ("sg13_lv_pmos", "0.13u"),
    "nh": ("sg13_hv_nmos", "0.45u"), "ph": ("sg13_hv_pmos", "0.4u"),
}
COLS, DX, DY = 10, 220, 170


class Cell:
    """One schematic: MOS devices and subcell instances joined by net labels."""

    def __init__(self, name: str, pins: list[tuple[str, str]], title: str):
        self.name, self.pins, self.title = name, pins, title
        self.items: list[str] = []
        self.count = 0
        self.labels = 0
        self.notes: list[str] = []

    def _slot(self) -> tuple[int, int]:
        col, row = self.count % COLS, self.count // COLS
        self.count += 1
        return col * DX, row * DY

    def _label(self, x: float, y: float, net: str, flip: int) -> None:
        self.labels += 1
        self.items.append(
            f"C {{lab_pin.sym}} {x:g} {y:g} 0 {flip} "
            f"{{name=l{self.labels} sig_type=std_logic lab={net}}}"
        )

    def note(self, text: str) -> None:
        self.notes.append(text)

    def row(self) -> None:
        """Start the next device on a fresh row."""
        if self.count % COLS:
            self.count += COLS - self.count % COLS

    def mos(self, kind: str, name: str, d: str, g: str, s: str, b: str,
            w: float, l: float | None = None, ng: int = 1, m: int = 1) -> None:
        model, lmin = MODELS[kind]
        length = lmin if l is None else f"{l:g}u"
        x, y = self._slot()
        self.items.append(
            f"C {{sg13g2_pr/{model}.sym}} {x} {y} 0 0 {{name={name}\n"
            f"l={length}\nw={w:g}u\nng={ng}\nm={m}\nmodel={model}\nspiceprefix=X\n}}"
        )
        top, bottom = (d, s) if kind[0] == "n" else (s, d)
        self._label(x + 20, y - 30, top, 1)
        self._label(x + 20, y + 30, bottom, 1)
        self._label(x + 20, y, b, 1)
        self._label(x - 20, y, g, 0)

    def inst(self, cell: "Cell", name: str, nets: dict[str, str]) -> None:
        x, y = self._slot()
        self.count += 1  # a subcell symbol is two grid slots wide
        self.items.append(f"C {{{cell.name}.sym}} {x + 100} {y} 0 0 {{name={name}}}")
        for (pin, _), (px, py) in zip(cell.pins, cell.pin_xy()):
            self._label(x + 100 + px, y + py, nets[pin], 0 if px < 0 else 1)

    # -- shared sub-structures ------------------------------------------------
    def inv(self, name, a, y, wn, wp, vdd="vdd", vss="vss", ng=1):
        self.mos("nl", f"MN{name}", y, a, vss, vss, wn, ng=ng)
        self.mos("pl", f"MP{name}", y, a, vdd, vdd, wp, ng=ng)

    def tgate(self, name, a, y, n_gate, p_gate, wn, wp):
        self.mos("nl", f"MN{name}", a, n_gate, y, "vss", wn)
        self.mos("pl", f"MP{name}", a, p_gate, y, "vdd", wp)

    def latch(self, name, d, q, qb, open_n, open_p):
        """Static transmission-gate latch, transparent while open_n is high."""
        store = f"{name}_s"
        self.tgate(f"{name}I", d, store, open_n, open_p, 1.0, 2.0)
        self.inv(f"{name}F", store, qb, 1.0, 2.5)
        self.inv(f"{name}Q", qb, q, 1.0, 2.5)
        self.tgate(f"{name}K", q, store, open_p, open_n, 0.5, 1.0)

    # -- files ----------------------------------------------------------------
    def pin_xy(self) -> list[tuple[int, int]]:
        left = [p for p in self.pins if p[1] != "out"]
        right = [p for p in self.pins if p[1] == "out"]
        where = {}
        for side, x in ((left, -100), (right, 100)):
            for i, (pin, _) in enumerate(side):
                where[pin] = (x, 20 * i - 10 * (len(side) - 1))
        return [where[pin] for pin, _ in self.pins]

    def write(self) -> None:
        lines = [HEADER.rstrip("\n")]
        lines.append(f"T {{{self.title}}} -60 -330 0 0 0.6 0.6 {{}}")
        for i, text in enumerate(self.notes):
            lines.append(f"T {{{text}}} -60 {-290 + 28 * i} 0 0 0.3 0.3 {{}}")
        symbol = {"in": "ipin", "out": "opin", "inout": "iopin"}
        for i, (pin, direction) in enumerate(self.pins):
            lines.append(
                f"C {{{symbol[direction]}.sym}} {-320} {-100 + 30 * i} 0 0 "
                f"{{name=pin{i} lab={pin}}}"
            )
        lines += self.items
        (HERE / f"{self.name}.sch").write_text("\n".join(lines) + "\n")

        xy = self.pin_xy()
        half = 10 * max(len([p for p in self.pins if p[1] != "out"]),
                        len([p for p in self.pins if p[1] == "out"])) + 10
        sym = [
            "v {xschem version=3.4.7 file_version=1.2}", "G {}",
            'K {type=subcircuit\nformat="@name @pinlist @symname"\n'
            'template="name=x1"\n}',
            "V {}", "S {}", "E {}",
            f"L 4 -80 {-half} 80 {-half} {{}}", f"L 4 -80 {half} 80 {half} {{}}",
            f"L 4 -80 {-half} -80 {half} {{}}", f"L 4 80 {-half} 80 {half} {{}}",
            f"T {{@symname}} -70 {-half - 28} 0 0 0.3 0.3 {{}}",
            f"T {{@name}} -70 {half + 6} 0 0 0.25 0.25 {{}}",
        ]
        for (pin, direction), (x, y) in zip(self.pins, xy):
            inner = -80 if x < 0 else 80
            sym.append(f"L 4 {x} {y} {inner} {y} {{}}")
            sym.append(
                f"B 5 {x - 2.5:g} {y - 2.5:g} {x + 2.5:g} {y + 2.5:g} "
                f"{{name={pin} dir={direction}}}"
            )
            anchor, flip = (inner + 5, 0) if x < 0 else (inner - 5, 1)
            sym.append(f"T {{{pin}}} {anchor} {y - 6} 0 {flip} 0.2 0.2 {{}}")
        (HERE / f"{self.name}.sym").write_text("\n".join(sym) + "\n")


def lane() -> Cell:
    c = Cell(
        "tmds_lane",
        [("d0", "in"), ("d1", "in"), ("ck", "in"), ("vcasc", "in"), ("vbn", "in"),
         ("vbl", "in"), ("vdd", "inout"), ("vss", "inout"),
         ("padp", "out"), ("padn", "out")],
        "tmds_lane: final 2:1 serializer stage, pre-driver and open-drain output stage (one lane)",
    )
    c.note("d0/d1 = ser[0]/ser[1] of rtl/tmds_serializer.v, ck = clk_half. d0 is sent while ck is high, d1 while ck is low.")
    c.note("Row 1: clock buffer. Rows 2-4: retiming latches LA (d0), LB and LC (d1). Row 5: differential 2:1 mux.")
    c.note("Row 6: pre-driver. Row 7: LV steering pair, tail, HV open-drain cascodes and the AVCC-biased bleeds.")
    # clock buffer: ckn = not ck, ckp = ck
    c.inv("CK1", "ck", "ckn", 3.0, 7.5)
    c.inv("CK2", "ckn", "ckp", 3.0, 7.5)
    # retiming: LA and LB open while ck is low, LC open while ck is high
    c.row(); c.latch("LA", "d0", "q0", "q0b", "ckn", "ckp")
    c.row(); c.latch("LB", "d1", "q1a", "q1ab", "ckn", "ckp")
    c.row(); c.latch("LC", "q1a", "q1", "q1b", "ckp", "ckn")
    # differential 2:1 mux: true and complement paths are the same structure
    c.row()
    c.tgate("XT0", "q0", "mt", "ckp", "ckn", 2.0, 4.0)
    c.tgate("XT1", "q1", "mt", "ckn", "ckp", 2.0, 4.0)
    c.tgate("XC0", "q0b", "mc", "ckp", "ckn", 2.0, 4.0)
    c.tgate("XC1", "q1b", "mc", "ckn", "ckp", 2.0, 4.0)
    # pre-driver: two inverters per leg, cross-coupled at the middle node
    c.row()
    c.inv("DT1", "mt", "pt", 2.0, 5.0)
    c.inv("DC1", "mc", "pc", 2.0, 5.0)
    c.inv("XA", "pt", "pc", 0.5, 1.2)
    c.inv("XB", "pc", "pt", 0.5, 1.2)
    c.inv("DT2", "pt", "gn", 1.2, 5.6, ng=2)   # gn = data: pad N sinks on a one
    c.inv("DC2", "pc", "gp", 1.2, 5.6, ng=2)   # gp = not data
    # output stage
    c.row()
    c.mos("nl", "MSWP", "midp", "gp", "tail", "vss", 200.0, ng=40)
    c.mos("nl", "MSWN", "midn", "gn", "tail", "vss", 200.0, ng=40)
    c.mos("nl", "MTAIL", "tail", "vbn", "vss", "vss", 10.0, l=1.0, ng=2, m=160)
    c.mos("nh", "MCP", "padp", "vcasc", "midp", "vss", 300.0, ng=30)
    c.mos("nh", "MCN", "padn", "vcasc", "midn", "vss", 300.0, ng=30)
    c.mos("nh", "MBLP", "midp", "vbl", "vss", "vss", 2.0, l=2.0, m=12)
    c.mos("nh", "MBLN", "midn", "vbl", "vss", "vss", 2.0, l=2.0, m=12)
    return c


def bias() -> Cell:
    c = Cell(
        "tmds_bias",
        [("vref", "in"), ("rext", "inout"), ("avcc", "inout"), ("vss", "inout"),
         ("vcasc", "out"), ("vbn", "out"), ("vbl", "out")],
        "tmds_bias: cascode-gate network, V-to-I and tail reference (AVCC domain, no VDD1V2 pin)",
    )
    c.note("Row 1: AVCC stack. vcasc = (AVCC + VGS of MSN) / 2; vbl biases the bleeds and the OTA tail. MOS capacitors hold the ratio on fast AVCC edges.")
    c.note("Row 2: V-to-I. The OTA forces VREF on the REXT pin (external resistor to ground); MP1/MP2 copy the current into the LV diode MND (vbn).")
    c.mos("ph", "MS1", "vcasc", "vcasc", "avcc", "avcc", 2.0, l=8.0)
    c.mos("ph", "MS2", "vbl", "vbl", "vcasc", "vcasc", 6.0, l=8.0)
    c.mos("nh", "MSN", "vbl", "vbl", "vss", "vss", 2.0, l=2.0)
    c.mos("ph", "MCT", "avcc", "vcasc", "avcc", "avcc", 10.0, l=10.0, m=24)
    c.mos("nh", "MCB", "vss", "vcasc", "vss", "vss", 10.0, l=10.0, m=16)
    c.row()
    c.mos("nh", "MT5", "otail", "vbl", "vss", "vss", 2.0, l=2.0, m=4)
    c.mos("nh", "M1", "omir", "vref", "otail", "vss", 20.0, l=1.0, ng=2, m=2)
    c.mos("nh", "M2", "oout", "rext", "otail", "vss", 20.0, l=1.0, ng=2, m=2)
    c.mos("ph", "M3", "omir", "omir", "avcc", "avcc", 10.0, l=2.0, m=2)
    c.mos("ph", "M4", "oout", "omir", "avcc", "avcc", 10.0, l=2.0, m=2)
    c.mos("nh", "MCC", "vss", "oout", "vss", "vss", 10.0, l=10.0, m=4)
    c.mos("nh", "MF", "pdio", "oout", "rext", "vss", 40.0, l=0.5, ng=4)
    c.mos("ph", "MP1", "pdio", "pdio", "avcc", "avcc", 10.0, l=2.0, m=12)
    c.mos("ph", "MP2", "vbn", "pdio", "avcc", "avcc", 10.0, l=2.0, m=12)
    c.mos("nl", "MND", "vbn", "vbn", "vss", "vss", 10.0, l=1.0, ng=2, m=4)
    return c


def top(lane_cell: Cell, bias_cell: Cell) -> Cell:
    pins = [("ck", "in")]
    for n in ("0", "1", "2", "c"):
        pins += [(f"d0_{n}", "in"), (f"d1_{n}", "in")]
    pins += [("vref", "in"), ("rext", "inout"), ("avcc", "inout"),
             ("vdd", "inout"), ("vss", "inout")]
    for n in ("0", "1", "2", "c"):
        pins += [(f"tx{n}p", "out"), (f"tx{n}n", "out")]
    c = Cell("tmds_tx_drv", pins,
             "tmds_tx_drv: three data lanes, the clock lane and the shared bias")
    c.note("Lanes 0-2 are the data channels of spec section 1; lane c carries the forwarded-clock character through the same cell.")
    c.note("vdd = VDD1V2 (serializer stage, pre-driver). avcc = the 3.3 V pin that feeds only the bias cell. The pads are open drain.")
    for n in ("0", "1", "2", "c"):
        c.inst(lane_cell, f"xlane{n}", {
            "d0": f"d0_{n}", "d1": f"d1_{n}", "ck": "ck", "vcasc": "vcasc",
            "vbn": "vbn", "vbl": "vbl", "vdd": "vdd", "vss": "vss",
            "padp": f"tx{n}p", "padn": f"tx{n}n"})
    c.inst(bias_cell, "xbias", {
        "vref": "vref", "rext": "rext", "avcc": "avcc", "vss": "vss",
        "vcasc": "vcasc", "vbn": "vbn", "vbl": "vbl"})
    return c


def main() -> None:
    lane_cell, bias_cell = lane(), bias()
    for cell in (lane_cell, bias_cell, top(lane_cell, bias_cell)):
        cell.write()
        print(f"wrote {cell.name}.sch / .sym")


if __name__ == "__main__":
    main()
