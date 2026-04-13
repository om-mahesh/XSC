/*
 * XSC gem5 instruction definitions
 * Stochastic Computing ISA Extension for PicoRV32 / RV32IMAC
 *
 * Provides functional models for SCGEN, SCDOT, SCACC, SCRD.
 */

#ifndef __ARCH_RISCV_INSTS_XSC_HH__
#define __ARCH_RISCV_INSTS_XSC_HH__

#include <string>
#include "arch/riscv/insts/static_inst.hh"
#include "base/statistics.hh"

namespace gem5::RiscvISA {

// -------------------------------------------------------------------
// Base class for all XSC instructions
// -------------------------------------------------------------------
class XscBase : public RiscvStaticInst
{
  protected:
    using RiscvStaticInst::RiscvStaticInst;
};

// -------------------------------------------------------------------
// SCGEN — Generate 32-bit stochastic bitstream
//   Encoding: custom-0 (0x0B), funct3=0x0, funct7=0x00
//   rd = scgen(rs1[15:0] seed, rs2[2:0] perm)
// -------------------------------------------------------------------
class ScGen : public XscBase
{
  public:
    ScGen(const char* mnem, ExtMachInst machInst, OpClass opClass)
        : XscBase(mnem, machInst, opClass) {}

    Fault execute(ExecContext *xc, trace::InstRecord *traceData) const override;
    std::string generateDisassembly(
            Addr pc, const loader::SymbolTable *symtab) const override;
};

// -------------------------------------------------------------------
// SCDOT — Correlation-aware stochastic dot product
//   Encoding: custom-1 (0x2B), funct3=0x1, funct7=0x00
//   rd = popcount(rs1 AND rs2)  [accumulated, updates XSC SCC state]
// -------------------------------------------------------------------
class ScDot : public XscBase
{
  public:
    ScDot(const char* mnem, ExtMachInst machInst, OpClass opClass)
        : XscBase(mnem, machInst, opClass) {}

    Fault execute(ExecContext *xc, trace::InstRecord *traceData) const override;
    std::string generateDisassembly(
            Addr pc, const loader::SymbolTable *symtab) const override;
};

// -------------------------------------------------------------------
// SCACC — Accumulate single-stream popcount
//   Encoding: custom-0 (0x0B), funct3=0x1, funct7=0x00
//   rd = popcount(rs1)  [accumulated]
// -------------------------------------------------------------------
class ScAcc : public XscBase
{
  public:
    ScAcc(const char* mnem, ExtMachInst machInst, OpClass opClass)
        : XscBase(mnem, machInst, opClass) {}

    Fault execute(ExecContext *xc, trace::InstRecord *traceData) const override;
    std::string generateDisassembly(
            Addr pc, const loader::SymbolTable *symtab) const override;
};

// -------------------------------------------------------------------
// SCRD — Read SCC correlation register
//   Encoding: custom-0 (0x0B), funct3=0x2, funct7=0x00
//   rd = current 8-bit SCC estimate (process-level scratchpad)
// -------------------------------------------------------------------
class ScRd : public XscBase
{
  public:
    ScRd(const char* mnem, ExtMachInst machInst, OpClass opClass)
        : XscBase(mnem, machInst, opClass) {}

    Fault execute(ExecContext *xc, trace::InstRecord *traceData) const override;
    std::string generateDisassembly(
            Addr pc, const loader::SymbolTable *symtab) const override;
};

} // namespace gem5::RiscvISA

#endif // __ARCH_RISCV_INSTS_XSC_HH__
