"""
XSC v2 Verification Test 2: SCC Monitor — cocotb (Icarus)
"""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge


def lfsr_step(state: int) -> int:
    feedback = state & 1
    state >>= 1
    if feedback:
        state ^= 0xB400
    return state & 0xFFFF


def scc_reg_signed(val: int) -> int:
    v = val & 0xFFFF
    if v & 0x8000:
        return v - 0x10000
    return v


def q14_to_float(s: int) -> float:
    return float(s) / 16384.0


async def reset_dut(dut):
    dut.rst_n.value = 0
    dut.valid.value = 0
    dut.sample_a.value = 0
    dut.sample_b.value = 0
    dut.threshold.value = 1638
    for _ in range(3):
        await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)


@cocotb.test()
async def test_a_zero_correlation(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    thr = 1638
    dut.threshold.value = thr

    state_a = 0x1234
    state_b = 0x5678
    for _ in range(128):
        ba = state_a & 1
        bb = state_b & 1
        dut.sample_a.value = ba
        dut.sample_b.value = bb
        dut.valid.value = 1
        state_a = lfsr_step(state_a)
        state_b = lfsr_step(state_b)
        await RisingEdge(dut.clk)

    dut.valid.value = 0
    await RisingEdge(dut.clk)

    scc_i = scc_reg_signed(int(dut.scc_reg.value))
    hc = int(dut.high_corr.value)
    dut._log.info(
        f"Test A: scc_reg=0x{int(dut.scc_reg.value) & 0xFFFF:04X} "
        f"({q14_to_float(scc_i):.4f}) high_corr={hc}"
    )

    assert abs(scc_i) < thr, f"|scc_reg|={abs(scc_i)} must be < threshold {thr}"
    assert hc == 0, "high_corr must stay deasserted for independent streams"


@cocotb.test()
async def test_b_max_positive(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut.threshold.value = 1638
    state = 0xDEAD
    scc_at_96 = 0
    for cycle in range(96):
        bit = state & 1
        dut.sample_a.value = bit
        dut.sample_b.value = bit
        dut.valid.value = 1
        state = lfsr_step(state)
        await RisingEdge(dut.clk)
        if cycle == 95:
            scc_at_96 = scc_reg_signed(int(dut.scc_reg.value))

    dut.valid.value = 0
    await RisingEdge(dut.clk)

    scc_i = scc_reg_signed(int(dut.scc_reg.value))
    hc = int(dut.high_corr.value)
    dut._log.info(
        f"Test B: scc_reg@cycle96={scc_at_96} ({q14_to_float(scc_at_96):.4f}) "
        f"final scc={scc_i} high_corr={hc}"
    )

    assert scc_at_96 > int(0.95 * 16384), (
        f"scc_reg at cycle 96 must be near max positive, got {scc_at_96}"
    )
    assert hc == 1, "high_corr should assert for identical streams"


@cocotb.test()
async def test_c_max_negative(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut.threshold.value = 1638
    state = 0xBEEF
    scc_at_96 = 0
    for cycle in range(96):
        bit = state & 1
        dut.sample_a.value = bit
        dut.sample_b.value = 1 - bit
        dut.valid.value = 1
        state = lfsr_step(state)
        await RisingEdge(dut.clk)
        if cycle == 95:
            scc_at_96 = scc_reg_signed(int(dut.scc_reg.value))

    dut.valid.value = 0
    await RisingEdge(dut.clk)

    scc_i = scc_reg_signed(int(dut.scc_reg.value))
    hc = int(dut.high_corr.value)
    dut._log.info(
        f"Test C: scc_reg@cycle96={scc_at_96} ({q14_to_float(scc_at_96):.4f}) "
        f"final scc={scc_i} high_corr={hc}"
    )

    assert scc_at_96 < int(-0.95 * 16384), (
        f"scc_reg at cycle 96 must be near max negative, got {scc_at_96}"
    )
    assert hc == 1, "high_corr should assert for strong negative correlation"


@cocotb.test()
async def test_d_warmup_suppression(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut.threshold.value = 1638
    state = 0xCAFE
    early = False
    # Identical streams; RTL allows high_corr once sample_count reaches 32,
    # i.e. after the 32-nd valid sample. Suppress for the first 31 post-reset cycles.
    for i in range(31):
        bit = state & 1
        dut.sample_a.value = bit
        dut.sample_b.value = bit
        dut.valid.value = 1
        state = lfsr_step(state)
        await RisingEdge(dut.clk)
        if int(dut.high_corr.value) == 1:
            early = True
            dut._log.error(f"high_corr asserted early at sample index {i}")
            break

    assert not early, "high_corr must not assert during first 31 valid samples"

    for i in range(33):
        bit = state & 1
        dut.sample_a.value = bit
        dut.sample_b.value = bit
        dut.valid.value = 1
        state = lfsr_step(state)
        await RisingEdge(dut.clk)

    dut._log.info(
        f"Test D after 64 identical samples: high_corr={int(dut.high_corr.value)} "
        f"scc_reg=0x{int(dut.scc_reg.value)&0xFFFF:04X}"
    )
    assert int(dut.high_corr.value) == 1, "high_corr should assert after warm-up"


@cocotb.test()
async def test_e_threshold_sensitivity(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    # Very low threshold in Q1.14 units → easier to trip high_corr
    dut.threshold.value = 500
    state = 0x1111
    fired = False
    for cycle in range(96):
        bit = state & 1
        dut.sample_a.value = bit
        dut.sample_b.value = bit
        dut.valid.value = 1
        state = lfsr_step(state)
        await RisingEdge(dut.clk)
        if cycle >= 31 and int(dut.high_corr.value) == 1:
            fired = True
            dut._log.info(f"high_corr fired at cycle {cycle}")
            break

    assert fired, "high_corr must fire when |SCC| exceeds lowered threshold"
