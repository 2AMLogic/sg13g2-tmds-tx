"""Spec D1 on the same four-stage encoder interface before and after mapping."""

import os
from itertools import product
from pathlib import Path

import cocotb
from cocotb.triggers import Timer
from test_channel import CONTROL, encode

STATES = range(-8, 9, 2)
PAIRS = set(product(STATES, range(256)))


def active_video():
    # Find one byte for each possible transition. All nine states can be
    # reached from zero, the set is closed, and each can return to zero.
    steer = {}
    for rd, byte in sorted(PAIRS):
        _, after = encode(byte, rd)
        assert after in STATES
        steer.setdefault((rd, after), byte)

    # One continuous active run. Each triplet starts and ends at zero.
    for rd, byte in sorted(PAIRS):
        _, after = encode(byte, rd)
        yield steer[0, rd]
        yield byte
        yield steer[after, 0]

    # Exercise longer histories without steering back to zero.
    for i in range(256):
        yield (73 * i + 19) % 256


async def pixel(dut, byte):
    dut.data.value = byte if byte is not None else 0
    dut.de.value = int(byte is not None)
    dut.clk.value = 0
    await Timer(6734, unit="ps")
    dut.clk.value = 1
    await Timer(6734, unit="ps")
    word = dut.tmds.value
    assert word.is_resolvable, f"unknown TMDS character {word}"
    return int(word)


@cocotb.test()
async def exhaustive_d1(dut):
    if not __debug__:
        raise RuntimeError("D1 requires Python assertions")
    dut.ctrl.value = 0
    dut.rst.value = 1
    reset_word = await pixel(dut, None)
    assert reset_word == CONTROL[0]
    dut.rst.value = 0

    stream = list(active_video())
    results = {}
    reference_rd = observed_rd = 0
    # Input sampled at edge 1 appears at edge 4. Drain the last three
    # characters and credit a pair only after its output has passed.
    for index, stimulus in enumerate(stream + [None] * 3):
        word = await pixel(dut, stimulus)
        if index < 3:
            assert word == CONTROL[0]
            continue

        byte = stream[index - 3]
        pair = (observed_rd, byte)
        expected, reference_rd = encode(byte, reference_rd)
        observed_rd += 2 * word.bit_count() - 10
        where = f"character {index - 3}, RD {pair[0]:+d}, byte {byte:#04x}"
        assert word == expected, f"{where}: TMDS {word:#05x} != {expected:#05x}"
        assert observed_rd == reference_rd, (
            f"{where}: RD {observed_rd} != {reference_rd}"
        )
        # This mapping ties cnt[0] low and preserves the seven state bits.
        # Check the register too, independently of the transmitted balance.
        count = dut.cnt.value
        assert count.is_resolvable, f"{where}: unknown accumulator {count}"
        assert count.to_signed() == reference_rd, (
            f"{where}: cnt {count.to_signed()} != {reference_rd}"
        )
        results[pair] = (word, observed_rd)

    seen = results.keys()
    assert seen == PAIRS and len(seen) == 2304, (
        f"missing pairs {sorted(PAIRS - seen)}, extra {sorted(seen - PAIRS)}"
    )
    for rd in STATES:
        dut._log.info("RD %+d: %d/256 bytes passed", rd, sum(d == rd for d, _ in seen))
    dut._log.info("D1 passed %d pairs, %d active characters", len(seen), len(stream))

    # A compact raw record. Each line lists sixteen consecutive input bytes.
    report = Path(os.environ["COCOTB_RESULTS_FILE"]).with_name("pairs.txt")
    with report.open("w") as output:
        print("RD byte  TMDS/RD for byte + 0 through + f", file=output)
        for rd in STATES:
            for base in range(0, 256, 16):
                row = [results[rd, byte] for byte in range(base, base + 16)]
                codes = " ".join(f"{word:03x}/{after:+d}" for word, after in row)
                print(f"{rd:+d}   {base:02x}  {codes}", file=output)
