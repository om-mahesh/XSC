# AI handoff: Zybo Z7-10 (XSC + PicoRV32) — everything to know for FPGA bring-up

Copy everything below the line into your AI tool when you want it to help with **this repo** on **real hardware**.

---

## Role and goal

You are helping develop, build, program, and test an FPGA design for **Digilent Zybo Z7-10** (`xc7z010clg400-1`). The repo combines **PicoRV32** (RISC-V soft core), **XSC v2** (custom PCPI accelerator in SystemVerilog), and optionally a **Zynq PS** bare-metal **USB-UART bridge** so the PC can talk to the design over the **same micro-USB cable** as JTAG—**no external USB-TTL on PL pins**.

Primary success criteria for “board + one cable”:

- Program the FPGA reliably.
- When using the **Zynq flow**, get **serial output on the correct Windows COM port** from **PS software** (`fpga/ps_bridge/main.c`) after **Vitis launch**, not from PL pins **G14/P14** (those do **not** connect to the onboard USB serial).

---

## Hardware facts (non-negotiable)

1. **USB cable** provides power, **JTAG/programming**, and (through the FT2232) a **PS UART** path on **Zynq MIO** — **not** the PicoRV32 `simpleuart` on arbitrary PL I/O.
2. **Onboard USB-UART** is tied to **PS UART** (this project uses **UART1**, **MIO 48–49** per block design). The **PL UART** in `fpga/xsc.xdc` (historical **G14/P14**) is **only** for an external adapter or Pmod UART — **changing XDC alone cannot move PicoRV32 UART to the built-in USB COM port**.
3. **Windows** may expose **two COM ports** for one cable — one is often not the application UART. If serial is blank, **try the other COM port**.
4. **Serial settings**: **115200 8N1**, **no hardware flow control** unless the user explicitly uses it.

---

## Repository layout (important paths)

- **Frozen official HIL path**: **Zynq only** — `fpga/zynq_xsc_system_top` + PS UART + **`rtl/xsc_hil_csr_axil.v`** (AXI4-Lite ↔ PicoRV32 @ **0x0400_0000**). Do **not** use PL **G14/P14** UART for host tests.
- **PL-only (bring-up / legacy)**: Vivado top **`fpga/picorv32_zybo_pl_top.v`** (ties off HIL wires); core **`fpga/picorv32_top.v`**, `fpga/xsc.xdc` (**K17** clk, **M14/M15**; **G14/P14** not used for Zynq HIL).
- **PL-only bitstream**: `fpga/create_project.tcl` → `.../impl_1/picorv32_zybo_pl_top.bit` (fallback `picorv32_top.bit`).
- **Zynq PS + PL wrapper**: `fpga/zynq_xsc_system_top.v`, BD **`S_AXI_HIL`** (**Master** port from interconnect → PL) → **`xsc_hil_csr_axil`** AXI slave, `fpga/create_zynq_project.tcl`, `fpga/xsc_zynq.xdc`.
- **Zynq Vivado project**: `fpga/vivado_xsc_zynq/xsc_zybo_zynq.xpr`, bitstream `.../impl_1/zynq_xsc_system_top.bit`.
- **Firmware init for PicoRV32 BRAM**: `fpga/firmware.mem` (`$readmemh` in `picorv32_top.v`).
- **PS bare-metal bridge source**: `fpga/ps_bridge/main.c`, build notes `fpga/ps_bridge/BUILD.txt`.
- **Firmware** (PS-scheduled tests, no UART to host): `firmware/xsc_test.c`, `firmware/hil_reg_map.h` → **`fpga/firmware.mem`** (`make` in `firmware/` with RISC-V GCC).
- **PS UART HIL bridge**: `fpga/ps_bridge/main.c` — commands **PING HELP STATUS RUN n RUNALL**; prints **`TEST_n:PASS:hex`** for automation.
- **Python HIL**: `fpga/run_hil_tests.py` sends **RUNALL**, writes `fpga/results/*/raw_uart_log.txt`, `.csv`, `.json`.
- **Program device Tcl** (when HW manager is open): `fpga/program_device.tcl` — prefers PL-only bit; **falls back** to Zynq bit if absent.

---

## Two valid FPGA flows (do not confuse them)

### A) PL-only (`picorv32_top`)

- **Use when**: quick logic test, no PS, external USB-UART wired to **G14/P14** *or* no PC serial needed (LED only).
- **Clock**: **~62.5 MHz** effective (`xsc.xdc` **16 ns** period); **125 MHz** did not meet timing for this netlist on `-1` speed grade (see `fpga/FPGA_REPORT.md`).
- **UART**: `simpleuart` **DEFAULT_DIV** parameterized; default **26** at ~62.5 MHz for ~115200 baud.
- **Build**: from `fpga/`: `vivado -mode batch -source create_project.tcl` then `vivado -mode batch -source build_bitstream.tcl` (or use existing `.xpr`).

### B) Zynq PS + PL (`zynq_xsc_system_top`) — “board + one cable”

- **Use when**: PC serial must use **onboard USB** via **PS UART1**; **five tests** driven from **`ps_bridge`** via **HIL CSRs**.
- **Block design**: **PS7** + **`M_AXI_GP0`** + **AXI interconnect (1 MI)** + **`S_AXI_HIL`** external **Master** port (matches **`M00_AXI`**) → RTL top’s HIL AXI-Lite slave; export **`pl_fclk`** only.
- **ILA / debug**: `(* mark_debug *)` on **`dbg_ctrl` / `dbg_status`** in CSR; add **ILA** in Vivado (“Set Up Debug”) on those nets if required.
- **Critical BD rule**: connect **`processing_system7_0/FCLK_CLK0`** → **`processing_system7_0/M_AXI_GP0_ACLK`** (otherwise **BD 41-758** validation error).
- **Fabric clock**: **50 MHz** (`PCW_FPGA0_PERIPHERAL_FREQMHZ`); `picorv32_top` instantiated with **UART_DEFAULT_DIV = 42** in wrapper for ~115200 baud.
- **PL `simpleuart` RX** tied idle high; **PC link is PS UART**, not PL UART pins.
- **Digilent board files**: Vivado must know **`digilentinc.com:zybo-z7-10:part0:1.2`** (copy `vivado-boards/new/board_files/*` to `<Vivado>/data/boards/board_files/`). `create_zynq_project.tcl` tries **1.2** first, then fallbacks.
- **Boardtcl 53-1 / no preset**: if `board_part` is missing, PS DDR preset may be wrong — fix board files before trusting silicon bring-up.

---

## Vivado command cheat sheet (from `fpga/`)

```text
# Zynq project (create / regenerate)
vivado -mode batch -source create_zynq_project.tcl

# Bitstream
vivado -mode batch -source build_zynq_bitstream.tcl

# Export fixed platform for Vitis (after impl)
vivado -mode batch -source export_xsa.tcl
# → fpga/export/xsc_zynq.xsa (if script paths match)
```

Open GUI, **File → Export → Export Hardware** with **Include bitstream** if Tcl path differs.

---

## Vitis / bare-metal (required for onboard COM in Zynq flow)

1. Create **platform** from **`xsc_zynq.xsa`** (fixed, includes bitstream).
2. **Standalone** domain; generate BSP.
3. Application using **`fpga/ps_bridge/main.c`** (rebuild after any change).
4. **Launch**: must **run the PS application** — **programming only the `.bit` in Vivado does not execute ARM code**; USB UART will stay silent.
5. Prefer a launch configuration that **programs FPGA then runs elf**, or program `.bit` first, **reset PS**, then run app.
6. **`main.c` diagnostic lines**: prints **`UART alive`** **before** any **PL AXI GPIO** access (avoids appear-deadlock if PL missing). If output stops before **`GPIO ctrl OK`**, PL access failed (bitstream/order).

Confirm in generated **`xparameters.h`**:

- UART: **`XPAR_XUARTPS_1_DEVICE_ID`** when only UART1 is primary, or **`XPAR_XUARTPS_0_DEVICE_ID`** if BSP maps the single instance to UART1 **base** — `main.c` already prefers **1** then **0**.
- GPIO: **`XPAR_AXI_GPIO_CTRL_0_DEVICE_ID`**, **`XPAR_AXI_GPIO_STAT_0_DEVICE_ID`**.

---

## Serial / HIL expectations

- **`run_hil_tests.py`**: sends **`R`**, expects lines like **`TEST_n:PASS|FAIL:hex`**. That protocol matches **PicoRV32 firmware** printing on **`simpleuart`**. With Zynq, **PS UART** does not see that unless **PS code** bridges PL results or firmware UART is forwarded — **do not assume** this script passes without extending **`ps_bridge`** or the PL mailbox.
- **`ps_bridge`** today: **`R`** → reads **`axi_gpio_stat`** and prints **`PL_STATUS 0x........`**.

---

## Programming hardware (Vivado Hardware Manager)

1. Connect USB; power on.
2. Open target; detect **`xc7z010_1`**.
3. Program **`zynq_xsc_system_top.bit`** (Zynq) or **`picorv32_zybo_pl_top.bit`** (PL-only).
4. **`fpga/program_device.tcl`**: run **after** `open_hw` / `connect_hw_server` / `open_hw_target`.

---

## Common failures and fixes (checklist for the AI)

| Symptom | Likely cause | Fix |
|--------|----------------|-----|
| BD validate **M_AXI_GP0_ACLK** | Missing clock net | Tie **FCLK_CLK0** → **M_AXI_GP0_ACLK** |
| **No board_part** / Boardtcl 53-1 | Missing Digilent files | Install boards; use **zybo-z7-10:part0:1.2** |
| Serial **dead** after only Vivado program | PS never ran | **Vitis Run/Debug** or boot image |
| **Wrong COM** | Dual FTDI | Try other COM; 115200 8N1 |
| Hang before first print (old `main`) | AXI GPIO before PL ready | Use current **`UART alive`** first; ensure bitstream loaded before PS AXI |
| **`run_hil_tests.py`** fails | Protocol mismatch | Extend PS bridge or script |

---

## What you must NOT assume

- **Do not** tell the user to “fix USB serial” by only moving **`uart_tx`/`rx`** constraints to MIO pins — **MIO is PS-only**, not routable as generic PL GPIO without PS + valid design.
- **Do not** assume **one** programming step gives **both** loaded **PL** and **running** **`ps_bridge.elf`** — two subsystems (**PL + PS**).

---

## If the user asks for “next improvement”

Reasonable backlog: **AXI-Lite mailbox** (cmd/status/data) in PL for structured tests; **`ps_bridge`** formats **`TEST_*`** lines to satisfy **`run_hil_tests.py`**; optional **Processor System Reset** in BD to silence **BD 41-1348** AXI reset warnings.

---

*End of handoff prompt.*
