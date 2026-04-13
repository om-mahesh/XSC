"""
XSC v2 Verification Test 4: xsc_top integration — cocotb (Icarus)
"""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge


def build_r_type(opcode, rd, funct3, rs1, rs2, funct7=0):
    insn = 0
    insn |= opcode & 0x7F
    insn |= (rd & 0x1F) << 7
    insn |= (funct3 & 0x7) << 12
    insn |= (rs1 & 0x1F) << 15
    insn |= (rs2 & 0x1F) << 20
    insn |= (funct7 & 0x7F) << 25
    return insn


def build_scgen(rd, rs1, rs2):
    return build_r_type(0x0B, rd, 0, rs1, rs2, 0)


def build_scdot(rd, rs1, rs2):
    return build_r_type(0x2B, rd, 1, rs1, rs2, 0)


def build_scrd(rd):
    return build_r_type(0x0B, rd, 2, 0, 0, 0)


def build_scwt(rd, rs1):
    return build_r_type(0x0B, rd, 3, rs1, 0, 0)


def scc_lower_signed(rd_val: int) -> int:
    s = rd_val & 0xFFFF
    if s & 0x8000:
        return s - 0x10000
    return s


async def pcpi_issue(dut, insn: int, rs1: int, rs2: int) -> int:
    """Drive one PCPI transaction; return rd when ready."""
    dut.pcpi_insn.value = insn
    dut.pcpi_rs1.value = rs1 & 0xFFFFFFFF
    dut.pcpi_rs2.value = rs2 & 0xFFFFFFFF
    dut.pcpi_valid.value = 1
    rd = 0
    for _ in range(500):
        await RisingEdge(dut.clk)
        if int(dut.pcpi_ready.value) == 1:
            rd = int(dut.pcpi_rd.value) & 0xFFFFFFFF
            dut.pcpi_valid.value = 0
            break
    else:
        dut.pcpi_valid.value = 0
        raise TimeoutError("pcpi_ready timeout")

    for _ in range(3):
        await RisingEdge(dut.clk)
    return rd


@cocotb.test()
async def test_xsc_full_integration(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())

    dut.rst_n.value = 0
    dut.pcpi_valid.value = 0
    dut.pcpi_insn.value = 0
    dut.pcpi_rs1.value = 0
    dut.pcpi_rs2.value = 0
    for _ in range(5):
        await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)

    insn_scgen = build_scgen(rd=1, rs1=1, rs2=2)
    insn_scdot = build_scdot(rd=2, rs1=1, rs2=2)
    insn_scrd = build_scrd(rd=3)
    insn_scwt = build_scwt(rd=4, rs1=5)

    dut._log.info("Step 1: SCGEN seed=0xBEEF perm=0")
    a = await pcpi_issue(dut, insn_scgen, 0xBEEF, 0)
    dut._log.info(f"  bitstream A = 0x{a:08X}")

    await RisingEdge(dut.clk)

    dut._log.info("Step 2: SCGEN seed=0xDEAD perm=1")
    b = await pcpi_issue(dut, insn_scgen, 0xDEAD, 1)
    dut._log.info(f"  bitstream B = 0x{b:08X}")

    await RisingEdge(dut.clk)

    dut._log.info("Step 3: SCDOT rs1=A rs2=B")
    acc_ab = await pcpi_issue(dut, insn_scdot, a, b)
    dut._log.info(f"  accumulator after A·B = 0x{acc_ab:08X}")

    await RisingEdge(dut.clk)

    dut._log.info("Step 4: SCRD")
    scc1 = await pcpi_issue(dut, insn_scrd, 0, 0)
    dut._log.info(f"  SCRD raw=0x{scc1:08X} scc={scc_lower_signed(scc1)}")

    await RisingEdge(dut.clk)

    dut._log.info("Step 5: SCWT threshold=0x0800")
    _ = await pcpi_issue(dut, insn_scwt, 0x0800, 0)

    await RisingEdge(dut.clk)

    dut._log.info("Step 6: SCRD (SCC estimate unchanged by threshold write)")
    scc2 = await pcpi_issue(dut, insn_scrd, 0, 0)
    dut._log.info(f"  SCRD raw=0x{scc2:08X} scc={scc_lower_signed(scc2)}")
    assert (
        scc2 == scc1
    ), f"SCWT must not modify scc_reg: before 0x{scc1:08X} after 0x{scc2:08X}"

    await RisingEdge(dut.clk)

    dut._log.info("Step 7: 8× SCDOT identical 0xDEADBEEF")
    pat = 0xDEADBEEF
    last = acc_ab
    for i in range(8):
        last = await pcpi_issue(dut, insn_scdot, pat, pat)
        dut._log.info(f"  call {i}: accum=0x{last:08X}")

    await RisingEdge(dut.clk)

    dut._log.info("Step 8: SCRD after correlated bursts")
    scc_final = await pcpi_issue(dut, insn_scrd, 0, 0)
    sf = scc_lower_signed(scc_final)
    dut._log.info(f"  SCRD raw=0x{scc_final:08X} scc={sf}")

    thr = 0x0800
    assert abs(sf) > thr, (
        f"expect |SCC| > threshold {thr} after correlated dots; got scc={sf}"
    )
