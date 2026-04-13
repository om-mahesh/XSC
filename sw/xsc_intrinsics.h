/*
 * XSC Intrinsics Header
 * Provides C-callable wrappers for XSC custom instructions.
 *
 * Usage: #include "xsc_intrinsics.h"
 *
 * Instruction encoding uses RISC-V .insn r directive:
 *   .insn r opcode, funct3, funct7, rd, rs1, rs2
 */

#ifndef XSC_INTRINSICS_H
#define XSC_INTRINSICS_H

/*
 * SCGEN: Generate 32-bit stochastic bitstream
 *   seed[15:0]  = LFSR seed
 *   perm[2:0]   = permutation index (0-7)
 *   returns     = 32-bit packed bitstream
 *
 * Encoding: custom-0 (0x0B), funct3=0, funct7=0
 */
static inline unsigned int xsc_scgen(unsigned int seed, unsigned int perm) {
    unsigned int result;
    asm volatile (
        ".insn r 0x0B, 0, 0, %0, %1, %2"
        : "=r"(result)
        : "r"(seed), "r"(perm)
    );
    return result;
}

/*
 * SCDOT: Correlation-aware stochastic dot product
 *   stream_a = 32-bit packed bitstream A
 *   stream_b = 32-bit packed bitstream B
 *   returns  = accumulated popcount(A AND B)
 *
 * Encoding: custom-1 (0x2B), funct3=1, funct7=0
 */
static inline unsigned int xsc_scdot(unsigned int stream_a, unsigned int stream_b) {
    unsigned int result;
    asm volatile (
        ".insn r 0x2B, 1, 0, %0, %1, %2"
        : "=r"(result)
        : "r"(stream_a), "r"(stream_b)
    );
    return result;
}

/*
 * SCACC: Accumulate single-stream popcount
 *   stream  = 32-bit packed bitstream
 *   returns = accumulated popcount
 *
 * Encoding: custom-0 (0x0B), funct3=1, funct7=0
 */
static inline unsigned int xsc_scacc(unsigned int stream) {
    unsigned int result;
    asm volatile (
        ".insn r 0x0B, 1, 0, %0, %1, x0"
        : "=r"(result)
        : "r"(stream)
    );
    return result;
}

/*
 * SCRD: Read SCC register
 *   returns = {24'b0, scc_estimate[7:0]}
 *             SCC value = result / 128.0
 *
 * Encoding: custom-0 (0x0B), funct3=2, funct7=0
 */
static inline unsigned int xsc_scrd(void) {
    unsigned int result;
    asm volatile (
        ".insn r 0x0B, 2, 0, %0, x0, x0"
        : "=r"(result)
    );
    return result;
}

/*
 * Software popcount (reference implementation)
 */
static inline unsigned int xsc_sw_popcount(unsigned int x) {
    x = x - ((x >> 1) & 0x55555555);
    x = (x & 0x33333333) + ((x >> 2) & 0x33333333);
    x = (x + (x >> 4)) & 0x0F0F0F0F;
    return (x * 0x01010101) >> 24;
}

#endif /* XSC_INTRINSICS_H */
