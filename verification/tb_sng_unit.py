"""
XSC v2 Verification Test 1: SNG Unit — cocotb (Icarus)
"""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge


async def reset_dut(dut):
    dut.rst_n.value = 0
    dut.start.value = 0
    dut.seed.value = 0
    dut.perm_sel.value = 0
    for _ in range(3):
        await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)


async def run_scgen(dut, seed: int, perm: int) -> int:
    dut.seed.value = seed & 0xFFFF
    dut.perm_sel.value = perm & 7
    dut.start.value = 1
    await RisingEdge(dut.clk)
    dut.start.value = 0
    while True:
        await RisingEdge(dut.clk)
        if int(dut.valid.value) == 1:
            return int(dut.bitstream.value) & 0xFFFFFFFF


def count_bits_u32(x: int) -> int:
    return bin(x & 0xFFFFFFFF).count("1")


@cocotb.test()
async def test_sng_all_permutations_bias(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    seed_val = 0xDEAD
    failures = []

    for perm in range(8):
        bitcount = 0
        for _ in range(8):
            bs = await run_scgen(dut, seed_val, perm)
            bitcount += count_bits_u32(bs)
        total = 256
        p_one = bitcount / total
        dut._log.info(
            f"perm={perm} ones={bitcount}/{total} P(bit=1)={p_one:.4f}"
        )
        if not (0.35 <= p_one <= 0.65):
            failures.append((perm, bitcount, p_one))

    assert not failures, (
        "SNG bias check failed for: "
        + ", ".join(f"perm={p} ones={o} P={p1:.4f}" for p, o, p1 in failures)
    )


@cocotb.test()
async def test_sng_zero_seed_guard(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    bs = await run_scgen(dut, 0x0000, 0)
    dut._log.info(f"zero-seed bitstream=0x{bs:08X}")
    assert bs != 0, "zero-seed guard: output must not be all-zero"


@cocotb.test()
async def test_sng_perm0_vs_perm1(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    seed_val = 0xDEAD
    a = await run_scgen(dut, seed_val, 0)
    b = await run_scgen(dut, seed_val, 1)
    dut._log.info(f"perm0=0x{a:08X} perm1=0x{b:08X}")
    assert a != b, "perm 0 and 1 must differ for the same seed"
