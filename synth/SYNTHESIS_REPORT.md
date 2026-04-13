# XSC v2 SKY130 HD synthesis and STA summary

**Authoritative numbers for the paper** use the **division-free SCC** RTL (P≈0.5, no `isqrt`), matching `paper/sections/hardware.tex`. Logs: `synth/synth_clean.log`, netlist `synth/xsc_mapped.v`, STA `synth/sta_mapped_report.txt`. Gate equivalents: **GE = Yosys `Chip area` / 4.14 µm²**.

## XSC (`xsc_top`) — paper-aligned SCC (`synth_clean.tcl` → `xsc_mapped.v`)

| Metric | Value (measured) |
|--------|------------------|
| Total SKY130 cells | **2092** |
| Yosys chip area | **19242.204800** (µm²) |
| Gate equivalents | **4647.86** |

**100 MHz STA (OpenSTA 3.1, `synth/sta_mapped.tcl`)**  
Ideal clocks; `create_clock -period 10`; input delay 2 ns on `rst_n`, `pcpi_valid`, `pcpi_insn`, `pcpi_rs1`, `pcpi_rs2`; output delay 2 ns on outputs; netlist read from `/tmp/xsc_mapped.v` after copy from repo.

| Metric | Value |
|--------|--------|
| **WNS** (max delay / setup) | **0.00 ns** |
| **TNS** | **0.00 ns** |
| Worst reported setup path slack | **+1.4037 ns** (MET) |
| Data arrival on that path | **8.4744 ns** |
| Startpoint → endpoint | `pcpi_rs1[25]` (in) → `_6928_` (`sky130_fd_sc_hd__dfrtp_1`) |

All reported max-delay checks in `sta_mapped_report.txt` are **MET** (no `VIOLATED` setup paths). With this constraint deck, **timing closure at 100 MHz is achieved** (no positive WNS budget on the global summary line, but worst explicit setup slack is **+1.40 ns**).

**Power (`report_power`, default activity):** total **1.72×10⁻³ W** (internal 1.53×10⁻³ W, switching 1.96×10⁻⁴ W).

**Tools:** Yosys 0.33 + `abc -liberty … -D 10000`; OpenSTA built from [parallaxsw/OpenSTA](https://github.com/parallaxsw/OpenSTA) with CUDD in `~/.local` (WSL).

---

## PicoRV32 baseline (unchanged script)

| Metric | Value (measured, prior run) |
|--------|------------------|
| Cells | 7797 |
| Chip area | 75589.996800 |
| GE | **18258.45** |

Same corner library. PicoRV32 here is **core only** (no integrated SRAM macros). **Ratio** (per your definition): (4647.86 / 18258.45) × 100 ≈ **25.5%** — XSC extension logic under this synthesis is **smaller in GE** than this PicoRV32 netlist, not larger.

---

## Deprecated: full Pearson + combinational `isqrt` pass

Earlier runs (`synth/synth_log.txt`, `synth/sta_report.txt`) used Pearson with an unrolled binary-search `isqrt`. That produced **~4866** cells, **~103.8 ns** arrival, **WNS ≈ −93.9 ns**, and is **not** what Section IV describes. Do **not** use those figures in the paper.
