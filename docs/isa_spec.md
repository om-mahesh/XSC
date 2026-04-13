# XSC ISA Extension Specification v1.0

## Overview

XSC (eXtended Stochastic Computing) is a custom RISC-V ISA extension that adds
correlation-aware stochastic computing primitives to RV32I processors. It provides
four new instructions using the RISC-V custom opcode spaces.

**Target processor**: PicoRV32 (via PCPI co-processor interface)
**Encoding format**: R-type (all four instructions)
**Opcode spaces**: custom-0 (0x0B) and custom-1 (0x2B)

---

## Instruction Encoding Table

All XSC instructions use standard R-type format:
```
[31:25]  [24:20]  [19:15]  [14:12]  [11:7]   [6:0]
funct7   rs2      rs1      funct3   rd       opcode
```

| Instruction | Opcode   | funct3 | funct7      | Format | Latency   |
|-------------|----------|--------|-------------|--------|-----------|
| SCGEN       | 0000_1011 (0x0B) | 000 | 000_0000 | R-type | 1 cycle   |
| SCDOT       | 0010_1011 (0x2B) | 001 | 000_0000 | R-type | 2–4 cycles |
| SCACC       | 0000_1011 (0x0B) | 001 | 000_0000 | R-type | 1 cycle   |
| SCRD        | 0000_1011 (0x0B) | 010 | 000_0000 | R-type | 1 cycle   |

**Disambiguation**:
- SCGEN vs SCACC: Both on custom-0 but different funct3 (000 vs 001)
- SCDOT: Only instruction on custom-1 opcode space
- SCRD: Unique funct3 = 010 on custom-0

---

## Instruction Semantics

### SCGEN — Stochastic Number Generation

**Syntax**: `SCGEN rd, rs1, rs2`

**Operands**:
- rs1[15:0]: LFSR seed value (16-bit)
- rs1[23:16]: Reserved (future: threshold byte)
- rs2[2:0]: Permutation index (selects one of 8 LFSR tap permutations)
- rs2[31:3]: Reserved
- rd: 32-bit packed stochastic bitstream output

**Operation**:
```
LFSR.state ← rs1[15:0]
perm ← PERMUTATION_TABLE[rs2[2:0]]
for i in 0..31:
    LFSR.step()
    rd[i] ← perm(LFSR.state)  // single-bit output after permutation
SCC_MONITOR.update_source_A(rd)
```

**Behavior**:
- Loads a 16-bit Galois LFSR with the seed from rs1
- Runs the LFSR for 32 cycles, applying the selected bit permutation
- Packs the 32 output bits into rd
- The SCC monitor is notified of the new bitstream for tracking
- If seed is 0, LFSR auto-corrects to 0x0001 (avoid lockup state)

**Design justification**: Permuted LFSR sharing (Najafi et al., 2020) achieves
67% SCC reduction at zero area overhead. Exposing permutation selection via rs2
enables runtime SCC minimization — a capability no prior SNG design offers.

---

### SCDOT — Stochastic Correlation-Aware Dot Product

**Syntax**: `SCDOT rd, rs1, rs2`

**Operands**:
- rs1: 32-bit packed bitstream A
- rs2: 32-bit packed bitstream B
- rd: Accumulated binary result (popcount of AND product)

**Operation**:
```
product ← rs1 AND rs2          // 32 parallel AND gates
count ← POPCOUNT(product)      // 32-to-6 popcount tree
SCC_MONITOR.update(rs1, rs2)   // feed A, B to sliding window
rd ← rd_prev + count           // accumulate into 16-bit register
```

**Behavior**:
- Performs bit-parallel AND multiplication of two 32-bit bitstream chunks
- Counts the number of 1-bits using a popcount tree (Wallace tree)
- Adds the popcount to the accumulator (rd output from accumulator)
- Feeds both bitstreams to the SCC monitor for correlation tracking
- Latency: 2 cycles nominal, up to 4 if SCC monitor signals high correlation
  (the stall allows software to observe high_corr via SCRD and take action)

**Design justification**: AND-gate multiplication is the fundamental SC unipolar
operation. Integrating popcount conversion directly avoids the need for a separate
bit-counting instruction. The SCC feedback path is the core novelty of XSC.

---

### SCACC — Stochastic Accumulate

**Syntax**: `SCACC rd, rs1`

**Operands**:
- rs1: 32-bit packed bitstream
- rs2: Ignored (should be x0)
- rd: Accumulated popcount result

**Operation**:
```
count ← POPCOUNT(rs1)
rd ← accumulator + count
```

**Behavior**:
- Counts the number of 1-bits in a single 32-bit bitstream chunk
- Adds to the running accumulator
- Used for bias addition and single-operand accumulation in CNN layers
- Reuses the same popcount tree hardware as SCDOT
- 1-cycle latency

**Design justification**: Separating accumulation from dot product allows
flexible compute patterns (e.g., bias-only accumulation, normalization).
Reusing SCDOT's popcount tree means zero additional area.

---

### SCRD — Read SCC Register

**Syntax**: `SCRD rd`

**Operands**:
- rs1: Ignored (should be x0)
- rs2: Ignored (should be x0)
- rd: {24'b0, scc_register[7:0]} — zero-extended 8-bit SCC estimate

**Operation**:
```
rd ← {24'b0, SCC_MONITOR.scc_estimate}
```

**Behavior**:
- Reads the current 8-bit signed SCC estimate from the hardware monitor
- The SCC value represents SCC × 128 (fixed-point Q0.7 signed)
- Range: -128 (SCC = -1.0) to +127 (SCC ≈ +0.99)
- Value > 13 (0x0D) indicates |SCC| > 0.1 (default high_corr threshold)
- Read-only: software cannot write this register (hardware-managed)
- 1-cycle latency, zero overhead

**Design justification**: This is the signature novelty of XSC — the first
ISA-visible correlation metric in any stochastic computing system. By exposing
SCC state, software can implement adaptive algorithms (e.g., switching permutation
indices, adjusting bitstream lengths, or falling back to binary arithmetic when
correlation is too high).

---

## SCC Register Architecture

The SCC register is a hardware-managed 8-bit signed register:

```
Bit [7]: Sign bit
Bit [6:0]: Magnitude (|SCC| × 128)

SCC ≈ scc_register / 128.0
```

- Updated every 64 cycles by the SCC monitor sliding window
- Not directly writable by software (prevents invalid estimates)
- Cleared on processor reset
- When |scc_register| > THRESHOLD (default: 13), the `high_corr` flag is asserted

---

## Accumulator Architecture

A 16-bit accumulator register is shared between SCDOT and SCACC:

- Incremented by popcount result on each SCDOT/SCACC execution
- The SCDOT/SCACC result in rd reflects the accumulated value
- To reset: software can track its own running total or use a clear sequence
- Maximum value: 65535 (sufficient for 2048 × 32-bit chunks = 65536 total bits)

---

## RISC-V Compliance Notes

1. **No conflict with ratified extensions**: custom-0 and custom-1 are explicitly
   reserved for non-standard use per RISC-V ISA Manual §27.
2. **PicoRV32 PCPI compatible**: All instructions use R-type encoding, which PCPI
   forwards intact via pcpi_insn[31:0].
3. **No exception behavior**: XSC instructions never trap. Invalid seeds (0x0000)
   are silently corrected.
4. **Memory model**: XSC instructions do not access memory. All operands are in
   general-purpose registers.
