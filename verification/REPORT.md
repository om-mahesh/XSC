# XSC v2 Verification Report

**Date:** 2026-04-04  
**Environment:** WSL + Icarus Verilog 12.0 + cocotb 2.0.1 + Python 3.12  
**RTL path:** `c:\Users\omdag\OneDrive\Desktop\Xsc\rtl` (OneDrive copies may run slower than a Linux ext4 checkout)

---

## cocotb + Icarus (Makefile.sim)

| Suite | Command | Result |
|--------|---------|--------|
| SNG | `make -C verification/cocotb_sng SIM=icarus` | **3/3 PASS** |
| SCC monitor | `make -C verification/cocotb_scc SIM=icarus` | **5/5 PASS** |
| SCDOT | `make -C verification/cocotb_scdot SIM=icarus` | **5/5 PASS** |
| xsc_top | `make -C verification/cocotb_xsc_top SIM=icarus` | **Not signed off** — simulation does not complete the integration test in reasonable time on the setups tried (stall or premature sim end after Step 3 / SCDOT); PCPI decode in `xsc_top` was hardened with literal `funct3` decoding and numeric `instr_type` dispatch for Icarus. |

---

## RTL fixes in this round (summary)

- **`scc_monitor.sv`:** Signed SCC scaling; `numerator_scaled` hoisted (Yosys latch); `high_corr` derived from registered `scc_reg` (aligns with SW-visible SCC and removes combinational/NBA skew); 64-bit popcount split for tools; unrolled `isqrt` (no `for` in `always_comb`).
- **`scdot_unit.sv`:** `` `timescale ``; popcount as continuous assigns (Icarus); removes simulation hang / time-zero failure seen with `automatic`/function + `always_comb` interaction.
- **`xsc_top.sv`:** `` `timescale ``; instruction decode uses raw `3'bxxx` for `funct3`; main decoder uses numeric `instr_type` comparisons; `pcpi_issue` testbench holds `pcpi_valid` until `pcpi_ready` and clears `valid` in the same phase as sampling `ready`.
- **Formal wrappers** (`fv_scc_readonly.sv`, `fv_scc_monotone.sv`): procedural asserts instead of named SVA blocks (Yosys parser); `scc_readonly.sby` depth 15, `scc_monotone.sby` depth 80, engine `smtbmc z3`. Long runs may hit tool limits (Z3 pipe/boolector unroll errors were observed on this host); re-run locally after RTL changes.

---

## Formal (SymbiYosys)

Run from WSL:

```bash
cd verification/formal
sby -f scc_readonly.sby
sby -f scc_monotone.sby
```

Status: **not re-confirmed green** in this session after the latest RTL edits; Yosys elaboration previously required the `numerator_scaled` latch fix and SVA rewrites.

---

## Follow-ups

1. **xsc_top + Icarus:** Debug with waveforms or try **Verilator ≥ 5.036** for cocotb (this WSL image had 5.020).  
2. **Formal:** Prefer a fast Linux disk; reduce BMC depth or solver if engines crash.  
3. **Software ISA docs** (`sw/`, `docs/`) still describe SCDOT as custom-1 `0x2B` / `funct3=1`; RTL decode matches that encoding.

---

*Older narrative sections in prior versions of this file were based on a Python stand-in simulator, not on the cocotb+Icarus runs above.*
