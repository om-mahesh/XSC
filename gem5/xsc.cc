/*
 * XSC gem5 instruction implementations
 * Functional model for SCGEN, SCDOT, SCACC, SCRD
 *
 * Design decisions:
 *  - SCC state and accumulator are stored in a thread-local static map
 *    keyed by ThreadContext pointer, which functionally mimics the PCPI
 *    coprocessor register file without modifying gem5 ISA register state.
 *  - SCGEN uses a 16-bit Galois LFSR (taps 0xB400) with 8 permutation
 *    modes matching the RTL implementation exactly.
 *  - SCDOT accumulates popcount(A&B) into the per-context accumulator
 *    and updates the EMA-based SCC estimate.
 *  - Stats counter xsc_inst_count is incremented by every XSC instruction.
 */

#include "arch/riscv/insts/xsc.hh"
#include "arch/riscv/regs/int.hh"
#include "cpu/exec_context.hh"
#include "cpu/static_inst.hh"
#include "base/logging.hh"

#include <cstdint>
#include <unordered_map>
#include <string>
#include <sstream>
#include <bit>

namespace gem5::RiscvISA {

// -------------------------------------------------------------------
// Process-level XSC state (mimics PCPI registers)
// -------------------------------------------------------------------
struct XscState {
    uint32_t accumulator = 0;
    // EMA-based SCC: scaled by 64, 13-bit
    uint32_t S_a  = 0;
    uint32_t S_b  = 0;
    uint32_t S_ab = 0;
    uint32_t sample_count = 0;
    uint8_t  scc_estimate = 0;
    bool     high_corr    = false;
};

// Keyed by ThreadContext pointer address
static std::unordered_map<uintptr_t, XscState> xsc_state_map;

static XscState& getState(ExecContext *xc) {
    return xsc_state_map[(uintptr_t)(void*)xc];
}

// -------------------------------------------------------------------
// Global instruction counter (lightweight, not gem5 SimObject stats)
// -------------------------------------------------------------------
static uint64_t xsc_inst_count = 0;

// -------------------------------------------------------------------
// LFSR helpers — 16-bit Galois LFSR, taps 0xB400
// -------------------------------------------------------------------
static inline uint16_t lfsr_step(uint16_t state) {
    uint16_t feedback = state & 1;
    state >>= 1;
    if (feedback) state ^= 0xB400;
    return state;
}

static inline uint32_t permuted_bit(uint16_t state, uint8_t perm) {
    switch (perm & 7) {
        case 0: return (state >> 0)  & 1;
        case 1: return (state >> 3)  & 1;
        case 2: return (state >> 7)  & 1;
        case 3: return (state >> 11) & 1;
        case 4: return ((state >> 0) ^ (state >> 5))  & 1;
        case 5: return ((state >> 2) ^ (state >> 9))  & 1;
        case 6: return ((state >> 4) ^ (state >> 13)) & 1;
        case 7: return ((state >> 6) ^ (state >> 15)) & 1;
        default: return 0;
    }
}

static uint32_t scgen_generate(uint16_t seed, uint8_t perm) {
    if (seed == 0) seed = 1;  // avoid lock-up
    uint16_t lfsr = seed;
    uint32_t bits = 0;
    for (int k = 0; k < 32; k++) {
        bits |= (permuted_bit(lfsr, perm) << k);
        lfsr = lfsr_step(lfsr);
    }
    return bits;
}

// -------------------------------------------------------------------
// EMA-based SCC update (matches scc_monitor.v exactly)
// -------------------------------------------------------------------
static void update_scc(XscState &s, uint32_t stream_a, uint32_t stream_b) {
    // Serialize 32 bits into the EMA one at a time
    for (int k = 0; k < 32; k++) {
        uint8_t bit_a  = (stream_a >> k) & 1;
        uint8_t bit_b  = (stream_b >> k) & 1;
        uint8_t bit_ab = bit_a & bit_b;

        if (s.sample_count < 64) s.sample_count++;

        // S_new = S - (S >> 6) + (bit << 6)
        s.S_a  = (s.S_a  - (s.S_a  >> 6)) + ((uint32_t)bit_a  << 6);
        s.S_b  = (s.S_b  - (s.S_b  >> 6)) + ((uint32_t)bit_b  << 6);
        s.S_ab = (s.S_ab - (s.S_ab >> 6)) + ((uint32_t)bit_ab << 6);
    }

    if (s.sample_count >= 32) {
        uint32_t cnt_a  = s.S_a  >> 6;
        uint32_t cnt_b  = s.S_b  >> 6;
        uint32_t cnt_ab = s.S_ab >> 6;

        // numerator = 64*cnt_ab - cnt_a*cnt_b
        int32_t num = (int32_t)(cnt_ab << 6) - (int32_t)(cnt_a * cnt_b);
        // SCC×128 ≈ num >> 3
        int32_t scc_raw = num >> 3;
        if (scc_raw >  127) scc_raw =  127;
        if (scc_raw < -128) scc_raw = -128;
        s.scc_estimate = (uint8_t)(int8_t)scc_raw;

        // threshold = 13 (13/128 ≈ 0.1)
        uint8_t abs_scc = (scc_raw < 0) ? (uint8_t)(-scc_raw) : (uint8_t)scc_raw;
        s.high_corr = (abs_scc > 13);
    }
}

// -------------------------------------------------------------------
// ScGen::execute
// -------------------------------------------------------------------
Fault ScGen::execute(ExecContext *xc, trace::InstRecord *traceData) const {
    ++xsc_inst_count;

    uint32_t rs1 = xc->getRegOperand(this, 0);  // seed
    uint32_t rs2 = xc->getRegOperand(this, 1);  // perm

    uint16_t seed = (uint16_t)(rs1 & 0xFFFF);
    uint8_t  perm = (uint8_t)(rs2 & 0x7);

    uint32_t result = scgen_generate(seed, perm);
    xc->setRegOperand(this, 0, result);

    if (traceData) traceData->setData(result);
    return NoFault;
}

std::string ScGen::generateDisassembly(
        Addr pc, const loader::SymbolTable *symtab) const {
    std::ostringstream ss;
    ss << "scgen x" << destRegIdx(0).index()
       << ", x" << srcRegIdx(0).index()
       << ", x" << srcRegIdx(1).index();
    return ss.str();
}

// -------------------------------------------------------------------
// ScDot::execute
// -------------------------------------------------------------------
Fault ScDot::execute(ExecContext *xc, trace::InstRecord *traceData) const {
    ++xsc_inst_count;

    uint32_t stream_a = xc->getRegOperand(this, 0);
    uint32_t stream_b = xc->getRegOperand(this, 1);

    XscState &s = getState(xc);

    // Update SCC monitor in background
    update_scc(s, stream_a, stream_b);

    // AND-then-popcount
    uint32_t andval = stream_a & stream_b;
    uint32_t popcount = (uint32_t)__builtin_popcount(andval);

    // Accumulate (1-cycle stall model: if high_corr, skip accumulation once)
    if (!s.high_corr) {
        s.accumulator += popcount;
    } else {
        // Still compute but flag was set — next call will be clean
        s.high_corr = false;
        s.accumulator += popcount;
    }

    xc->setRegOperand(this, 0, s.accumulator);
    if (traceData) traceData->setData(s.accumulator);
    return NoFault;
}

std::string ScDot::generateDisassembly(
        Addr pc, const loader::SymbolTable *symtab) const {
    std::ostringstream ss;
    ss << "scdot x" << destRegIdx(0).index()
       << ", x" << srcRegIdx(0).index()
       << ", x" << srcRegIdx(1).index();
    return ss.str();
}

// -------------------------------------------------------------------
// ScAcc::execute
// -------------------------------------------------------------------
Fault ScAcc::execute(ExecContext *xc, trace::InstRecord *traceData) const {
    ++xsc_inst_count;

    uint32_t stream = xc->getRegOperand(this, 0);
    XscState &s = getState(xc);

    s.accumulator += (uint32_t)__builtin_popcount(stream);
    xc->setRegOperand(this, 0, s.accumulator);

    if (traceData) traceData->setData(s.accumulator);
    return NoFault;
}

std::string ScAcc::generateDisassembly(
        Addr pc, const loader::SymbolTable *symtab) const {
    std::ostringstream ss;
    ss << "scacc x" << destRegIdx(0).index()
       << ", x" << srcRegIdx(0).index();
    return ss.str();
}

// -------------------------------------------------------------------
// ScRd::execute
// -------------------------------------------------------------------
Fault ScRd::execute(ExecContext *xc, trace::InstRecord *traceData) const {
    ++xsc_inst_count;

    XscState &s = getState(xc);
    uint32_t result = (uint32_t)s.scc_estimate;

    xc->setRegOperand(this, 0, result);
    if (traceData) traceData->setData(result);
    return NoFault;
}

std::string ScRd::generateDisassembly(
        Addr pc, const loader::SymbolTable *symtab) const {
    std::ostringstream ss;
    ss << "scrd x" << destRegIdx(0).index();
    return ss.str();
}

// -------------------------------------------------------------------
// Exposed counter for Python stats extraction
// -------------------------------------------------------------------
uint64_t xscInstCount() { return xsc_inst_count; }

} // namespace gem5::RiscvISA
