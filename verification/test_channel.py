"""DVI 1.0 §3.2.2, Figure 3-5, one lane with a phase-locked 10:1 bit clock."""

from collections import deque

import cocotb
from cocotb.triggers import Timer

CONTROL = (0b1101010100, 0b0010101011, 0b0101010100, 0b1010101011)
# spec/target-spec.md §1, "Level-reference sequence": DVI 1.0 §§4.7.1, 4.7.4.
ALL_ONES, ALL_ZEROS, FIRST_ZERO_BYTE = 0b1111111111, 0b0000000000, 0b0100000000
LEVEL_REFERENCE_BYTES = [0x00, 0x00] + [0xfe, 0x00] * 12
HALF_UI_FS = round(1e15 / (2 * 742.5e6))


def encode(data, disparity):
    # Count the transitions an XOR chain would make between adjacent bits.
    # Complementing each transition (XNOR) is cheaper if four or more switch.
    xnor = (data >> 1).bit_count() >= 4
    bit = data & 1
    payload = bit
    for i in range(1, 8):
        bit ^= ((data >> i) & 1) ^ xnor
        payload |= bit << i

    balance = 2 * payload.bit_count() - 8
    invert = disparity * balance > 0 if disparity and balance else xnor
    symbol = (invert << 9) | ((not xnor) << 8) | (payload ^ (0xff if invert else 0))
    # Count physical transmitted bits, including both flags.
    return symbol, disparity + 2 * symbol.bit_count() - 10


async def drive_pixel(dut, data, ctrl, de):
    """Sample near the center of each UI, after both clocks' flops settle."""
    dut.data.value = data
    dut.ctrl.value = ctrl
    dut.de.value = de
    samples = []
    for ui in range(10):
        dut.clk_bit.value = 0
        await Timer(HALF_UI_FS, unit="fs")
        dut.clk_pix.value = int(ui < 5)
        dut.clk_bit.value = 1
        await Timer(HALF_UI_FS, unit="fs")
        samples.append((int(dut.clk_half.value), int(dut.ser.value)))
    return samples


async def check_stream(dut, stream):
    dut.rst.value = 1
    samples = await drive_pixel(dut, 0xff, 3, 1)
    assert samples == [(0, 0)] * 10
    assert int(dut.tmds.value) == CONTROL[0]
    assert dut.encoder.cnt.value.to_signed() == 0
    dut.rst.value = 0

    disparity = 0
    pipeline = deque([(CONTROL[0], 0)] * 3)
    previous = None
    first_six = []
    for index, (data, ctrl, de) in enumerate(stream):
        symbol, disparity = encode(data, disparity) if de else (CONTROL[ctrl], 0)
        pipeline.append((symbol, disparity))
        expected, expected_disparity = pipeline.popleft()

        samples = await drive_pixel(dut, data, ctrl, de)
        assert int(dut.tmds.value) == expected, f"pixel {index}: encoder"
        assert dut.encoder.cnt.value.to_signed() == expected_disparity, f"pixel {index}: disparity"

        bits = []
        for pair in range(5):
            high, low = samples[2 * pair : 2 * pair + 2]
            assert (high[0], low[0]) == (1, 0), f"pixel {index} pair {pair}: clock phase"
            assert high[1] == low[1], f"pixel {index} pair {pair}: unstable DDR inputs"
            bits.extend((high[1] & 1, low[1] >> 1))

        # Third rising clk_half edge presents pair 0. The last two pairs
        # therefore cross the next pixel edge. Never search for a word boundary.
        if previous is None:
            assert bits[:4] == [0] * 4
        else:
            received = sum(bit << i for i, bit in enumerate(first_six + bits[:4]))
            assert received == previous, f"pixel {index - 1}: serialized {received:#05x} != {previous:#05x}"
        previous, first_six = expected, bits[4:]


@cocotb.test()
async def channel_720p60(dut):
    dut.clk_pix.value = 0
    dut.clk_bit.value = 0
    dut.rst.value = 0
    await Timer(1, unit="fs")

    stream = []
    for byte in range(256):
        # Present every byte with incoming disparity 0, -8 and +8.
        for prefix in ((), (0x00,), (0x01,)):
            stream.append((byte ^ 0xff, byte % 4, 0))
            stream.extend((value, 0, 1) for value in prefix)
            stream.append((byte, 3, 1))
    # Uninterrupted active video, including a nonempty pipeline at reset.
    stream.extend(((73 * i + 19) % 256, 0, 1) for i in range(256))
    stream.extend((byte, 0, 1) for byte in (0xde, 0xad, 0xbe, 0xef))
    await check_stream(dut, stream)

    # Reset cuts the currently serialized character after three pairs.
    # Check restart with consecutive controls, new video, then drain the pipe.
    restart = [(0, ctrl, 0) for ctrl in (3, 1, 2, 0)]
    restart.extend((byte, 0, 1) for byte in (0xa3, 0x5c, 0xed, 0x01, 0x00))
    await check_stream(dut, restart + [(0, 1, 0)] * 4)


@cocotb.test()
async def level_reference_sequence(dut):
    """The DVI level-reference sequence is reachable from the pixel interface.

    `spec/target-spec.md` §1 states that both reference characters are in the
    encoder's output code set and documents the vector that produces them, so
    E2 measurement (a) may be driven end to end instead of injecting characters
    at the serializer's 10-bit input. This is that claim's testbench.
    """
    dut.clk_pix.value = 0
    dut.clk_bit.value = 0
    dut.rst.value = 0
    await Timer(1, unit="fs")

    # Blanking, then active video: a doubled 0x00 primes the running disparity
    # to -8, after which repeating 0x00/0xfe sustains the sequence.
    stream = [(0, 0, 0)] * 4
    stream.extend((byte, 0, 1) for byte in LEVEL_REFERENCE_BYTES)

    # The whole lane on this stimulus, against the independent reference model.
    await check_stream(dut, stream)

    # And the literal characters §1 names, read off the encoder output.
    dut.rst.value = 1
    await drive_pixel(dut, 0xff, 3, 1)
    dut.rst.value = 0
    observed = []
    for data, ctrl, de in stream:
        await drive_pixel(dut, data, ctrl, de)
        observed.append(int(dut.tmds.value))

    start = observed.index(ALL_ONES)
    assert observed[start - 1] == FIRST_ZERO_BYTE, \
        f"first active character {observed[start - 1]:#05x} != {FIRST_ZERO_BYTE:#05x}"
    tail = observed[start:]
    assert len(tail) >= 20, f"only {len(tail)} reference characters observed"
    expected = [ALL_ONES, ALL_ZEROS] * len(tail)
    assert tail == expected[: len(tail)], \
        "level-reference sequence broke: " + " ".join(f"{c:#05x}" for c in tail)
