# design

The transistor-level output path of the transmitter: the final 2:1 serializer
stage, the pre-driver, the open-drain output stage and the tail bias, for the
three data lanes and the clock lane. Schematic-level only: no layout exists,
and nothing here ratifies a spec row.

| File | Content |
|---|---|
| `tmds_lane.sch` | One lane: retiming latches and 2:1 mux, pre-driver, LV steering pair, tail and the HV open-drain cascodes |
| `tmds_bias.sch` | Shared cascode-gate network, V-to-I and tail reference |
| `tmds_tx_drv.sch` | Top cell: lanes `0`, `1`, `2` and `c` (clock) plus one bias cell |
| `netlist/tmds_tx_drv.spice` | `klt netlist` export of the top cell, the netlist every bench simulates |
| `gen_schematics.py` | Writes the `.sch` and `.sym` files; the device list in it is the source of the sizes |
| `xschemrc` | Project xschem configuration (PDK symbols plus this directory) |

The schematics are label-connected: every terminal carries a net label and
there are no drawn wires.

## Regenerate and check

```sh
python3 design/gen_schematics.py
klt netlist design/tmds_tx_drv.sch --rcfile design/xschemrc --pdk ihp-sg13g2 \
    --block --relative-paths -o design/netlist/tmds_tx_drv.spice
klt netlist design/tmds_tx_drv.sch --rcfile design/xschemrc --pdk ihp-sg13g2 \
    --block --relative-paths -o design/netlist/tmds_tx_drv.spice --check
```

Use `klt netlist`, not raw `xschem`. `--check` exits 3 when the committed
netlist no longer matches the schematics.

## Pins of `tmds_tx_drv`

| Pin | Role |
|---|---|
| `d0_<n>`, `d1_<n>` | `ser[0]`, `ser[1]` of `rtl/tmds_serializer.v` for lane `n`, at the half rate |
| `ck` | `clk_half`. `d0` is sent while it is high, `d1` while it is low |
| `vdd` | `VDD1V2`: serializer stage and pre-driver only |
| `avcc` | 3.3 V pin that feeds the bias cell only; in every bench it is the `AVCC` source |
| `vref` | 1.050 V reference input |
| `rext` | External resistor to ground, 4.2 kΩ |
| `tx<n>p`, `tx<n>n` | Open-drain pads, terminated 50 Ω to `AVCC` at the far end |

## How it works

**Final 2:1 stage.** `ser[1:0]` changes on the rising edge of `clk_half`, which
is also when `ser[0]` must be sent, so the stage retimes both bits first. Latch
`LA` (open while the clock is low) holds `ser[0]` through the next high phase.
`LB` (open low) and `LC` (open high) hold `ser[1]` through the next low phase.
Two transmission-gate multiplexers then select the true and the complement
outputs on the clock, so every output transition is timed by a clock edge and
the two polarities pass through identical structures. Latency is one
`clk_half` period.

**Pre-driver.** Two inverters per polarity, cross-coupled at the middle node.
The last inverter is deliberately weak (1.2 µm NMOS, 5.6 µm PMOS into a
200 µm gate): it sets the edge rate at the pads and makes the turn-off edge
slower than the turn-on edge, which reduces intra-pair skew.

**Output stage.** A 200 µm `sg13_lv_nmos` pair steers a 10 mA tail
(`sg13_lv_nmos`, L = 1 µm, mirrored 40:1). Each leg reaches its pad through a
300 µm `sg13_hv_nmos` common-gate device, which is the open-drain device.
A small `sg13_hv_nmos` bleed on each cascode source keeps that node defined
when its leg is off.

**Bias.** The bias cell has no `VDD1V2` pin, so it works whenever `AVCC` is
present.

- *Cascode gate.* A stack of two `sg13_hv_pmos` diodes on an `sg13_hv_nmos`
  diode divides `AVCC`; the cascode gate sits near 1.87 V. Gate capacitors to
  `AVCC` and to ground (MOS devices) are meant to hold the ratio on a fast
  `AVCC` edge.
- *Tail reference.* A five-transistor OTA forces `vref` on the `rext` pin
  through a source follower, so the reference current is `VREF / REXT`
  (250 µA). A PMOS mirror returns it to an LV diode that biases the four tails.

## Why the output stage is cascoded, and why the steering pair is LV

Two measurements on the PDK models decided it (single DC sweeps,
W = 10 µm, `V_DS` = 1.0 V for HV and 0.6 V for LV; reproduce with
`python3 sim/tx-drv/device_probe.py tt 27` and `... ss -40`):

| Device | Corner | `I_D` at `V_GS` = 1.0 V | `I_D` at `V_GS` = 0.8 V |
|---|---|---|---|
| `sg13_hv_nmos`, L = 0.45 µm | tt, 27 °C | 210 µA | 52 µA |
| `sg13_hv_nmos`, L = 0.45 µm | ss, −40 °C | 133 µA | 16 µA |
| `sg13_lv_nmos`, L = 0.13 µm | tt, 27 °C | 2.64 mA | 1.21 mA |
| `sg13_lv_nmos`, L = 0.13 µm | ss, −40 °C | 2.11 mA | 0.79 mA |

1. **An HV pair cannot be steered from 1.08 V logic.** With the gate at
   `VDD1V2` = 1.08 V and headroom left for a tail source, the HV device has
   about 0.8 V of `V_GS`. At ss, −40 °C that is 1.6 µA/µm, so 10 mA would need
   more than 6 mm of gate per leg. The LV device carries the same current in
   200 µm.
2. **An uncascoded pad device breaks the proposed S2 limit.** An off device
   with its drain on a pad at `AVCC` = 3.465 V and its gate at 0 V has
   `|V_GD|` = 3.465 V, above the 3.0 V S2 value, and an LV device cannot face
   the pad at all. The HV cascode with its gate near 1.87 V holds `|V_GD|` at
   the pad device near 1.6 V and keeps the LV pair below it.

The pad devices are therefore `sg13_hv_nmos` and open drain, as the project
requires, and the current is steered by the LV pair underneath them.

The cascode-gate level is a compromise between two proposed limits, and the
G135 record reports both sides: the HV device's `V_DS` at the instant a leg
turns on (S2, 3.0 V) falls as the level rises, and the LV drain voltage of an
off leg (S3, 1.6 V) rises with it.

## Declared externals (spec section 2.1)

| External | Nominal | Tolerance | Applied extremes |
|---|---|---|---|
| `vref` | 1.050 V | ±1.5 % | with `rext`, as one bias axis |
| `rext` | 4.2 kΩ | ±1 % | least current: `vref` −1.5 %, `rext` +1 %; most current: `vref` +1.5 %, `rext` −1 % |
| `clk_half` duty at the `ck` pin | 50 % | ±3 % | 47 % and 53 % |

`vref` is meant to come from `2AMLogic/sg13g2-bandgap`, pinned at
`52828545467f1d82d0e72e1756b1e626edd72b2e`. Its README targets 1.050 V, ±0.5 %
after a one-point trim at 27 °C and below 50 ppm/°C from −40 to 125 °C
(±0.83 % over that range). The ±1.5 % declared here covers the sum with
margin. That repository records its reference as a target, not as met, so the
tolerance is an assumption of this block, not a measured property of the
bandgap. The bandgap supplies a voltage, so the V-to-I is part of this block.

The 3 % duty tolerance is a budget for the standard-cell divider and clock
path that produce `clk_half`; it has not been derived from a timing report.

## Not yet verified

- **Bias loop.** Every bench starts from a DC operating point. The V-to-I
  loop's stability and the bias start-up have not been simulated.
- **Safe operating area.** The hot-plug, unpowered and ramp cases of spec
  section 4.3 (O, H1 to H4) have not been run. The gate capacitors and the
  `AVCC`-powered bleed are design intent for those cases, not evidence.
- **HV junctions.** Each pad drain reverse-biases its junction to the grounded
  substrate by the instantaneous pad voltage. The maximum G135 `AVCC` setting
  is 3.465 V. Switching overshoot can take a pad above that supply. S4 remains
  open for HV junction bias above 1.6 V under spec section 4.2.
- **Mismatch.** No Monte Carlo has been run.
- **ESD.** No ESD device is on the pads.
- Everything that needs layout: extracted parasitics, routed intra-pair skew,
  E4, E5, conductor currents.
