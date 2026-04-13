# XSC

XSC is a correlation-aware stochastic computing extension for a PicoRV32-based RISC-V edge processor flow.  
This repository contains architecture docs, RTL, verification, evaluation scripts, gem5 integration, and FPGA collateral.

## What XSC adds

XSC extends a baseline RV32I flow with stochastic-computing hardware primitives and software-visible controls:

- Correlation-aware stochastic datapath blocks
- SCC (Stochastic Correlation Coefficient) monitoring support
- ISA-facing integration around PicoRV32/PCPI interfaces
- End-to-end benchmarking and evaluation workflow

## Repository architecture

```
XSC/
|-- docs/              # ISA and mapping docs
|-- rtl/               # Core RTL: XSC units + top-level integration
|-- verification/      # Testbenches, cocotb, formal and execution scripts
|-- firmware/          # Bare-metal firmware and linker/startup files
|-- sw/                # Benchmark-oriented software payloads
|-- gem5/              # gem5-side extensions, matrix runners, experiment scripts
|-- evaluation/        # Metrics, plotting, and result aggregation
|-- benchmarks/        # Benchmark harness and datasets
|-- fpga/              # Vivado TCL flows and board-facing integration files
|-- synth/             # Logic synthesis scripts and reports
|-- scripts/           # Utility automation across build/eval flows
|-- results/           # Produced experiment summaries and CSV outputs
|-- artifact/          # Packaged artifact-side documentation
`-- README.md
```

## Key technical components

- `rtl/`: XSC compute units (`sng`, `scc_monitor`, `scdot`) and top-level wrappers
- `verification/`: unit + integration checks, simulator wrappers, and report generation
- `gem5/`: ISA-path experiments and benchmark matrix execution
- `evaluation/`: figure and metric generation for accuracy, scaling, and robustness studies
- `fpga/`: board bring-up scripts and implementation flow for Zybo-class targets

## Getting started

### 1) Inspect ISA and mapping documents

- `docs/isa_spec.md`
- `docs/deterministic_mapping.md`
- `docs/target_counter_map.md`

### 2) Run core verification

Use scripts in `verification/` for smoke and flow checks (Verilator/cocotb/formal depending on your environment).

### 3) Run gem5 and evaluation pipelines

- gem5 experiment drivers are in `gem5/`
- post-processing and plots are in `evaluation/` and `scripts/`

### 4) FPGA and synthesis flows

- Vivado TCL and board scripts: `fpga/`
- Synthesis scripts and reports: `synth/`

## Repository policy

- `paper/` and all `*.pdf` files are intentionally excluded from version control.
- Generated outputs (logs, binaries, simulator dumps, and tool build artifacts) are ignored via `.gitignore`.

## Authors

Om Maheshwari, Dr. Bikram Paul — IIT Mandi

## License

Research code. Add an explicit open-source license file before public redistribution.
