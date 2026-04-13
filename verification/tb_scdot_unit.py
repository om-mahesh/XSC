"""
XSC v2 Verification Test 3: SCDOT Unit — cocotb (Icarus)
"""


def popcount32(x: int) -> int:
    return bin(x & 0xFFFFFFFF).count("1")


import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge


async def reset_dut(dut):
    dut.rst_n.value = 0
    dut.start_dot.value = 0
    dut.start_acc.value = 0
    dut.sync_clear.value = 0
    dut.rs1.value = 0
    dut.rs2.value = 0
    dut.high_corr.value = 0
    for _ in range(3):
        await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)


async def pulse_start_dot(dut):
    dut.start_dot.value = 1
    await RisingEdge(dut.clk)
    assert int(dut.done.value) == 1, "done must assert same cycle as non-stalled SCDOT"
    dut.start_dot.value = 0
    await RisingEdge(dut.clk)


async def pulse_start_acc(dut):
    dut.start_acc.value = 1
    await RisingEdge(dut.clk)
    assert int(dut.done.value) == 1, "done must assert same cycle as non-stalled SCACC"
    dut.start_acc.value = 0
    await RisingEdge(dut.clk)


@cocotb.test()
async def test_a_known_dot(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut.sync_clear.value = 1
    await RisingEdge(dut.clk)
    dut.sync_clear.value = 0
    await RisingEdge(dut.clk)

    dut.rs1.value = 0xFFFFFFFF
    dut.rs2.value = 0xFFFFFFFF
    dut.high_corr.value = 0
    await pulse_start_dot(dut)
    r = int(dut.result.value) & 0xFFFFFFFF
    dut._log.info(f"Test A result={r}")
    assert r == 32


@cocotb.test()
async def test_b_zero_mask(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut.sync_clear.value = 1
    await RisingEdge(dut.clk)
    dut.sync_clear.value = 0
    await RisingEdge(dut.clk)

    dut.rs1.value = 0xFFFFFFFF
    dut.rs2.value = 0xFFFFFFFF
    await pulse_start_dot(dut)
    initial = int(dut.result.value) & 0xFFFFFFFF

    dut.rs1.value = 0x00000000
    dut.rs2.value = 0xFFFFFFFF
    await pulse_start_dot(dut)
    after = int(dut.result.value) & 0xFFFFFFFF
    dut._log.info(f"Test B initial={initial} after_zero={after}")
    assert after == initial


@cocotb.test()
async def test_c_accumulate_eight(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut.sync_clear.value = 1
    await RisingEdge(dut.clk)
    dut.sync_clear.value = 0
    await RisingEdge(dut.clk)

    pat = 0xAAAAAAAA
    per = popcount32(pat)
    assert per == 16
    for _ in range(8):
        dut.rs1.value = pat
        dut.rs2.value = pat
        await pulse_start_dot(dut)
    r = int(dut.result.value) & 0xFFFFFFFF
    dut._log.info(f"Test C result={r} expected=128")
    assert r == 128


@cocotb.test()
async def test_d_stall_one_cycle(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    async def measure_cycles(high_corr: int) -> int:
        dut.sync_clear.value = 1
        await RisingEdge(dut.clk)
        dut.sync_clear.value = 0
        await RisingEdge(dut.clk)
        dut.rs1.value = 0xAAAAAAAA
        dut.rs2.value = 0xAAAAAAAA
        dut.high_corr.value = high_corr
        dut.start_dot.value = 1
        await RisingEdge(dut.clk)
        cycles = 1
        if high_corr == 0:
            assert int(dut.done.value) == 1, "non-stalled SCDOT completes in one cycle"
            dut.start_dot.value = 0
            await RisingEdge(dut.clk)
            return cycles
        assert int(dut.done.value) == 0, "stalled path should not assert done first cycle"
        dut.start_dot.value = 0
        await RisingEdge(dut.clk)
        cycles += 1
        assert int(dut.done.value) == 1, "stalled SCDOT must finish on second cycle"
        await RisingEdge(dut.clk)
        return cycles

    n0 = await measure_cycles(0)
    n1 = await measure_cycles(1)
    dut._log.info(f"Test D cycles no_stall={n0} with_stall={n1}")
    assert n1 == n0 + 1, "stall must delay done by exactly 1 cycle"


@cocotb.test()
async def test_e_scacc(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut.sync_clear.value = 1
    await RisingEdge(dut.clk)
    dut.sync_clear.value = 0
    await RisingEdge(dut.clk)

    pat = 0xF0F0F0F0
    exp = popcount32(pat)
    dut.rs1.value = pat
    dut.rs2.value = 0xFFFFFFFF
    dut.high_corr.value = 0
    await pulse_start_acc(dut)
    r = int(dut.result.value) & 0xFFFFFFFF
    dut._log.info(f"Test E SCACC result={r} expected={exp}")
    assert r == exp
