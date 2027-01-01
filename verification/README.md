# Channel regression

From the repository root, with Icarus Verilog and Python 3.10+
on the path, run the same checks as CI.

```sh
sha256sum -c rtl/SHA256SUMS
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r verification/requirements.txt
make -C verification
```

The Python reference follows [DVI 1.0 §3.2.2, Figure 3-5](https://glenwing.github.io/docs/DVI-1.0.pdf#page=29).
It forms the XOR/XNOR chain one bit at a time and counts ones minus zeros
in the complete transmitted word.
Every byte enters with disparity 0, −8 and +8. The bench also checks all
four control symbols, the first active pixel after blanking, and a stream
of 256 consecutive active pixels. It compares the encoder output and signed
accumulator after the fourth sampling edge. [Test and reference](test_channel.py)

The pixel edge coincides with every tenth rising bit-clock edge. A bit
period is 1,346,802 fs, rounded to simulator precision. The serializer's
divider rises on the pixel edge after reset release, loads on the next
half-rate rising edge, and presents pair 0 on the third. Each high phase
carries the lower-index bit and each low phase the higher-index bit. The
bench checks both halves of every pair and reconstructs each character
across the next pixel boundary. Reset interrupts an active stream, holds
the divider and pair output low, and flushes the encoder before restart.
These are functional measurements at 74.25/371.25/742.5 MHz. SG13G2
timing closure requires physical implementation.

The analog fixture has its own ngspice preflight regression and PVT
selftest. Results are append-only. [Analog setup](../sim/README.md)

[Recorded channel and HV results](records/20261230-e157f67.md)

## D1 active video

The default CI command above also runs `make -C verification d1-rtl`.
For both RTL and the mapped encoder, set up [klt and the
PDK](../flow/README.md#d1-encoder-synthesis) and run from the repository root.

```sh
make -C verification d1
verification/d1-fault.sh
```

[The same cocotb test](test_d1.py) uses the independent `encode` function
from the channel regression. All nine even disparities from −8 through +8
are reachable in one byte from zero. The model checks closure under all
256 inputs. For each state and byte, a three-byte sequence enters that
state, exercises the byte and returns to zero, with data enable high.
A further 256 active bytes exercise longer histories. The four-stage
pipeline drains for three more clocks to check the last three bytes.

For each output the bench compares the 10-bit word, cumulative ones minus
zeros in the observed words and signed accumulator against the reference.
The saved mapping retains the accumulator with bit 0 tied low. Unknown
values fail. Coverage counts the observed incoming disparity and input byte
only after comparison. Both runs require all 2,304 distinct pairs.
The combined target compares their reports byte for byte, in
`verification/sim_build/{d1-rtl,d1-gates}/pairs.txt`.

Simulation uses a 13.468 ns clock and the unmodified PDK cell models,
without timing annotation. Icarus 13 warns about `ifnone` in the models'
`specify` blocks.

[The negative control](d1-fault.sh) flips the nonzero same-sign decision
in a scratch copy, synthesizes it and requires the freshness check to
reject the changed netlist. The test must then fail at the expected
character on both faulty designs. Logs stay in `flow/build/d1-fault/`.

[Recorded D1 results and fault controls](records/20270101-51ca88e.md)
