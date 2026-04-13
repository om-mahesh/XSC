# XSC v2 — Zybo Z7-10 FPGA report (Vivado 2024.1, Windows)

## Vivado runs performed

| Step | Result |
|------|--------|
| Project | `fpga/vivado_xsc/xsc_zybo.xpr` |
| First impl @ 125 MHz (`create_clock` 8 ns) | **Failed placement** — unused `ila_*` top-level ports treated as extra I/O. **Fixed** by removing those ports from `picorv32_top.v`. |
| Impl @ 125 MHz | **Timing not met** (WNS **−6.559 ns**). |
| Impl @ 16 ns period | **Timing met** — see below. |
| Bitstream (final, after UART divisor fix) | `fpga/vivado_xsc/xsc_zybo.runs/impl_1/picorv32_top.bit` (~2.08 MB) |

## Utilization (routed design)

From `fpga/vivado_xsc/reports/utilization.rpt` (**final** synth+impl that produced the bitstream below).

| Resource | Used | Available | % |
|----------|------|-----------|---|
| Slice LUTs | 2655 | 17600 | 15.09 |
| Slice Registers | 1451 | 35200 | 4.12 |
| Block RAM Tile (RAMB36) | 16 | 60 | 26.67 |

## Timing (final bitstream build)

- **Constraint:** `sys_clk` **period = 16.0 ns** → **62.5 MHz** (125 MHz oscillator on-board, but this PL design does **not** close timing at 8 ns on **xc7z010-1** for the current PicoRV32 + 64 KiB + XSC netlist).
- **Report:** `fpga/vivado_xsc/reports/timing_summary.rpt`
- **WNS:** **+0.689 ns**
- **TNS:** **0**
- **All user-specified timing constraints met:** **Yes**

Achievable **Fmax** (same corner, margin ~0): ~ **62.5 × 16 / (16 − 0.689) ≈ 65.4 MHz** (rule-of-thumb from WNS slack).

## Clock / UART

- `fpga/xsc.xdc` documents why **16 ns** is used.
- `simpleuart` **DEFAULT_DIV** set to **26** in `picorv32_top.v` for ~115200 baud at **62.5 MHz** CPU clock.

## Hardware-in-loop (HIL)

**Not executed here** (no serial link to your Zybo from this agent). After programming:

```text
python fpga/run_hil_tests.py --port COMx
```

## Zynq notes

- Bitgen reported **DRC ZPS7-1** (PS7 not in design). PL-only configuration is typical for lab JTAG loads; for production boot, you may need a **wrapper with Zynq PS** or a valid boot flow.

## ILA

- ILA **top-level ports were removed** so the design places on Z7010. Re-add probes via **Tools → Set Up Debug** in Vivado on internal nets if needed.

## First-run placement error (fixed)

```text
ERROR: [Place 30-58] IO placement is infeasible ... Term: ila_scc_reg[0] ...
```

**Cause:** Debug outputs were module ports without pin LOCs. **Fix:** drive only `clk`, `rst_n`, `uart_*`, `led[0]` from the board.
