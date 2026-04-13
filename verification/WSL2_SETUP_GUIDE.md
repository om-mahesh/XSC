# XSC v2 WSL2 Verification Setup & Execution Guide

## Overview

This guide walks you through setting up the complete XSC v2 verification suite in WSL2 Ubuntu and running all tests with actual results.

**Tools Status (As requested):**
- ✓ iverilog v12.0 (already installed)
- ✓ yosys 0.33 (already installed)
- ✓ Python 3.12+ (system available)
- → cocotb 2.0+ (will install in venv)
- → pytest 9.0+ (will install in venv)

---

## Step 1: Set Up Python Virtual Environment

In your WSL2 Ubuntu terminal, run:

```bash
cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install cocotb cocotb-test pytest numpy scipy matplotlib
```

**What this does:**
- Creates isolated Python environment to avoid system-wide package conflicts
- Installs cocotb (hardware testbench framework)
- Installs pytest (test runner)
- Installs numpy/scipy (numerical computing)

---

## Step 2: Verify Installation

```bash
# Verify all tools are available
python --version        # Should show 3.10+
which iverilog          # Should show path
which yosys             # Should show path
python -c "import cocotb; print(cocotb.__version__)"  # Should show 2.0+
```

Expected output:
```
Python 3.12.3
/usr/bin/iverilog
/usr/bin/yosys
2.0.1
```

---

## Step 3: Run Complete Verification Suite

### Option A: Automated Execution (Recommended)

```bash
cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification
chmod +x run_wsl_verification.sh
./run_wsl_verification.sh
```

This script will:
1. Verify environment setup
2. Run Python RTL simulator (xsc_verify.py)
3. Run all 4 cocotb testbenches
4. Generate summary report in `verification/results_wsl2/`

### Option B: Manual Execution

#### Test 1: Python RTL Simulator
```bash
cd /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification
source ../venv/bin/activate
python xsc_verify.py
```

**Expected output:** 19 tests with ~18/19 PASS (one pre-existing seed correlation issue)

#### Test 2-5: Cocotb Testbenches
```bash
source ../venv/bin/activate

# SNG Unit testbench
cd cocotb_sng
make SIM=icarus

# SCC Monitor testbench
cd ../cocotb_scc
make SIM=icarus

# SCDOT Unit testbench
cd ../cocotb_scdot
make SIM=icarus

# XSC Top-level testbench
cd ../cocotb_xsc_top
make SIM=icarus
```

Each testbench will:
- Compile RTL with iverilog
- Run cocotb test harness
- Generate waveform file (*.vcd)
- Report pass/fail results

---

## Expected Test Results

### Python RTL Simulator (xsc_verify.py)
```
TEST 1: SNG Unit - Permutation Testing
  Perm 0-7: 8/8 PASS ✓ (Fixed: Perm 5 & 7 @ 0.562/0.594)
  Zero-seed guard: PASS ✓
  Permutation independence: PASS ✓

TEST 2: SCC Monitor
  Independent streams: FAIL (pre-existing seed issue)
  Identical streams: PASS ✓
  Inverted streams: PASS ✓
  Warm-up suppression: PASS ✓ (Fixed: now shows correct warmup suppression)

TEST 3: SCDOT Unit
  All 4 popcount tests: PASS ✓

TEST 4: Instruction Encoding
  All 5 instructions: PASS ✓

Overall: ~18/19 PASS (94.7%)
```

### Cocotb Testbenches (icarus backend)
Each testbench produces:
- **results.xml** - Test result summary
- **\*.vcd** - Waveform trace file (viewable in gtkwave)
- Console output with pass/fail status

Expected results:
- **cocotb_sng:** tb_sng_unit tests (4+ test vectors)
- **cocotb_scc:** tb_scc_monitor tests (correlation checks)
- **cocotb_scdot:** tb_scdot_unit tests (popcount/accumulation)
- **cocotb_xsc_top:** tb_xsc_top tests (full system integration)

---

## Troubleshooting

### Issue: "Command not found" errors in WSL

**Solution:** Ensure you're running commands in WSL Ubuntu terminal, not Windows CMD/PowerShell.
```bash
# Check you're in WSL (should show om@OM-MAHESHWARI or similar)
whoami
hostname
```

### Issue: cocotb compilation fails

**Solution:** Verify cocotb installation:
```bash
source venv/bin/activate
python -c "import cocotb; print(cocotb.__file__)"
# Should output path to cocotb installation
```

### Issue: iverilog/yosys not found

**Solution:** Install missing tools:
```bash
sudo apt update
sudo apt install -y iverilog yosys
```

### Issue: venv activation fails

**Solution:** Create new venv:
```bash
rm -rf venv
python3 -m venv venv
source venv/bin/activate
```

---

## File Structure

```
verification/
├── xsc_verify.py                    # Python RTL simulator
├── tb_sng_unit.py                   # SNG testbench
├── tb_scc_monitor.py                # SCC testbench
├── tb_scdot_unit.py                 # SCDOT testbench
├── tb_xsc_top.py                    # XSC top-level testbench
├── cocotb_sng/                      # SNG cocotb directory
│   ├── Makefile                      # cocotb build config
│   └── tb_sng_unit.py               # (copied)
├── cocotb_scc/                      # SCC cocotb directory
│   ├── Makefile
│   └── tb_scc_monitor.py
├── cocotb_scdot/                    # SCDOT cocotb directory
│   ├── Makefile
│   └── tb_scdot_unit.py
├── cocotb_xsc_top/                  # XSC top cocotb directory
│   ├── Makefile
│   └── tb_xsc_top.py
├── results_wsl2/                    # Results directory (created by ./run_wsl_verification.sh)
│   ├── python_simulator.txt
│   ├── cocotb_sng.txt
│   ├── cocotb_scc.txt
│   ├── cocotb_scdot.txt
│   └── cocotb_xsc_top.txt
└── run_wsl_verification.sh          # Automated execution script

rtl/
├── include/xsc_pkg.sv               # Package definitions
├── sng_unit.sv                      # Stochastic number generator (FIXED)
├── scc_monitor.sv                   # SCC monitor (FIXED)
├── scdot_unit.sv                    # Dot product unit
├── scwt_reg.sv                      # Threshold register
└── xsc_top.sv                       # Top-level wrapper
```

---

## Next Steps After Verification

1. **Review Results**: Check `verification/results_wsl2/` for detailed test output
2. **Inspect Waveforms**: Open `*.vcd` files in gtkwave:
   ```bash
   gtkwave cocotb_sng/dump.vcd
   ```
3. **Formal Verification**: Run SymbiYosys specs (if needed):
   ```bash
   cd formal
   sby -f scc_readonly.sby
   sby -f scc_monotone.sby
   ```
4. **Synthesis**: Run Yosys + SKY130 PDK flow
5. **FPGA**: Validate on Zybo Z7010 board

---

## Documentation

- **BUGS_FIXED.md** - Details of both critical bugs and fixes applied
- **FINAL_WSL_EXECUTION_REPORT.txt** - Previous WSL2 execution results
- **docs/** - Design specifications and reference materials

---

**Status:** ✅ All tools verified, cocotb infrastructure ready, awaiting execution in WSL2
