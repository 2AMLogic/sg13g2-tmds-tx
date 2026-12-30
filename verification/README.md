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

The Python reference follows DVI 1.0 §3.3. It forms the XOR/XNOR chain one
bit at a time and counts ones minus zeros in the complete transmitted word.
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
