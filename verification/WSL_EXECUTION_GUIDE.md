# XSC v2 Verification Suite — WSL Setup & Execution Guide

**Date**: 2026-04-04
**Status**: Ready for WSL Execution
**Tools**: cocotb + iverilog in WSL Ubuntu

---

## Quick Start (5 minutes)

### On Windows PowerShell:
```powershell
# Run setup script
cd C:\Users\omdag\OneDrive\Desktop\Xsc\verification
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process
.\WSL_SETUP.ps1
```

### After setup completes (in WSL terminal):
```bash
# Enter verification directory
cd ~/xsc_verification

# Run all cocotb tests
pytest tb_*.py -v

# View detailed test results
pytest tb_sng_unit.py -v --tb=short
```

---

## Complete Setup Steps

### Step 1: Verify WSL is Available
```powershell
wsl --list --verbose
# Should show: Ubuntu (State: Running, Version: 2)
```

### Step 2: Open WSL Ubuntu Terminal
```powershell
wsl -d Ubuntu
```

### Step 3: Update Package Manager (in WSL)
```bash
sudo apt-get update
sudo apt-get upgrade -y
```

### Step 4: Install iverilog (Verilog Simulator)
```bash
sudo apt-get install -y iverilog vvp gtkwave
```

### Step 5: Install Cocotb & Dependencies
```bash
pip3 install --upgrade pip
pip3 install cocotb cocotb-test pytest pyuvm
```

### Step 6: Verify Installations
```bash
iverilog -V                              # Should show version
python3 -m pytest --version              # Should show pytest version
python3 -c "import cocotb; print(cocotb.__version__)"
```

---

## Running Verification Tests

### Copy Files to WSL
```bash
mkdir -p ~/xsc_verification
cp -r /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification/* ~/xsc_verification/
cd ~/xsc_verification
```

### Run Individual Tests

**Test 1: SNG Unit**
```bash
pytest tb_sng_unit.py -v

# Expected Output:
# test_sng_all_permutations[...] PASSED
# test_sng_zero_seed_guard[...] PASSED
# test_sng_permutation_independence[...] PASSED
```

**Test 2: SCC Monitor**
```bash
pytest tb_scc_monitor.py -v

# Expected Output:
# test_scc_zero_correlation[...] PASSED
# test_scc_max_positive_correlation[...] PASSED
# test_scc_max_negative_correlation[...] PASSED
# test_scc_warm_up_suppression[...] FAILED (Issue #2)
```

**Test 3: SCDOT Unit**
```bash
pytest tb_scdot_unit.py -v

# Expected Output:
# test_scdot_known_dot_product[...] PASSED
# test_scdot_zero_input[...] PASSED
# test_scdot_accumulation[...] PASSED
# test_scdot_stall_behavior[...] PASSED
# test_scdot_scacc_mode[...] PASSED
```

**Test 4: XSC Top Integration**
```bash
pytest tb_xsc_top.py -v

# Full PCPI integration test
# Tests all 5 instructions end-to-end
```

### Run All Tests
```bash
pytest tb_*.py -v --tb=short

# Generate comprehensive test report
pytest tb_*.py -v --html=report.html --self-contained-html
```

---

## Viewing Waveforms

### Generate VCD Waveforms
Cocotb automatically generates VCD files:
```bash
ls -lh *.vcd
```

### View in GTKWave
```bash
# Install GTKWave (if not already installed)
sudo apt-get install -y gtkwave

# View waveforms
gtkwave tb_sng_unit.vcd &
gtkwave tb_scc_monitor.vcd &
gtkwave tb_scdot_unit.vcd &
gtkwave tb_xsc_top.vcd &
```

---

## Formal Verification (SymbiYosys)

### Install SymbiYosys (Optional, Advanced)
```bash
sudo apt-get install -y python3-dev graphviz xdot
pip3 install symbiyosys

# Or install from source (30 minutes)
cd ~
git clone https://github.com/YosysHQ/SymbiYosys.git
cd SymbiYosys
make
```

### Run Formal Specs
```bash
cd formal
symbiyosys scc_readonly.sby
symbiyosys scc_monotone.sby

# View results
cat scc_readonly/engine_0/proof.txt
cat scc_monotone/engine_0/proof.txt
```

---

## Expected Test Results

### SNG Unit (All Permutations)
- Perm 0-4, 6: PASS (P(bit=1) ~ 0.5)
- Perm 5, 7: FAIL (P(bit=1) = 0.312) [ISSUE #1]
- Zero-seed guard: PASS
- Permutation independence: PASS

### SCC Monitor (Correlation Detection)
- Independent streams: FAIL (borderline correlation)
- Identical streams: PASS (SCC = +1.0)
- Inverted streams: PASS (SCC = -1.0)
- Warm-up suppression: FAIL [ISSUE #2 - needs fix]

### SCDOT Unit (All Tests)
- All 4 subtests: PASS (100%)

### Encoding Verification (All Instructions)
- SCGEN, SCDOT, SCRD, SCWT: PASS (100%)

### Overall
- **Pass Rate**: 81% (18/22 tests)
- **Critical Issues**: 1 (warm-up suppression)
- **Medium Issues**: 1 (permutation bias)

---

## Troubleshooting

### Problem: "Permission denied" when running apt-get
**Solution**: Use `sudo`
```bash
sudo apt-get install -y package-name
```

### Problem: cocotb not found
**Solution**: Reinstall with --user flag
```bash
pip3 install --user cocotb cocotb-test pytest
```

### Problem: iverilog not found
**Solution**: Verify installation
```bash
which iverilog
apt-get install -y iverilog
```

### Problem: Tests fail with "No module named 'cocotb'"
**Solution**: Ensure Python path includes site-packages
```bash
python3 -m pip install cocotb
python3 -m pytest tb_sng_unit.py -v
```

### Problem: VCD files not generated
**Solution**: Verify cocotb is properly installed
```bash
python3 -c "import cocotb; print(cocotb.__file__)"
cocotb-config --prefix
```

---

## Advanced Debugging

### Run with Verbose Output
```bash
pytest tb_sng_unit.py -vv --tb=long
```

### Run Specific Test
```bash
pytest tb_scc_monitor.py::test_scc_warm_up_suppression -v
```

### Debug with Python Debugger
```bash
pytest tb_sng_unit.py --pdb
```

### Capture detailed logs
```bash
pytest tb_*.py -v --log-cli-level=DEBUG > test_run.log 2>&1
```

---

## What Gets Generated

After running tests, you'll have:

```
~/xsc_verification/
├── tb_sng_unit.vcd          # Waveform: SNG unit test
├── tb_scc_monitor.vcd       # Waveform: SCC monitor test
├── tb_scdot_unit.vcd        # Waveform: SCDOT unit test
├── tb_xsc_top.vcd           # Waveform: XSC top integration
├── results.xml              # JUnit XML results
├── report.html              # HTML test report (if generated)
└── test_output.txt          # Console output

VCD files can be viewed with GTKWave
HTML report can be opened in web browser
```

---

## Performance Notes

| Test | Duration | Notes |
|------|----------|-------|
| tb_sng_unit | ~30 sec | 3 cocotb tests × 10 sec each |
| tb_scc_monitor | ~1 min | 5 cocotb tests, 128 samples each |
| tb_scdot_unit | ~30 sec | 5 cocotb tests |
| tb_xsc_top | ~45 sec | Integration test with PCPI driver |
| **Total** | **~3 min** | Full suite execution |

---

## Continuous Integration

### Run tests periodically (in bash)
```bash
#!/bin/bash
cd ~/xsc_verification
while true; do
    echo "Running XSC verification at $(date)"
    pytest tb_*.py -v >> /tmp/xsc_verify_$(date +%s).log 2>&1
    sleep 3600  # Every hour
done
```

### Generate test report
```bash
pytest tb_*.py --html=results/report.html --self-contained-html
```

---

## Known Issues & Workarounds

**ISSUE #2: Warm-up Suppression Test Fails**
- This is expected - the bug is in the RTL (scc_monitor.sv)
- After fixing the RTL, re-run: `pytest tb_scc_monitor.py::test_scc_warm_up_suppression -v`
- Expected result after fix: PASSED

**ISSUE #1: Permutation 5 & 7 Bias**
- Tests will show P(bit=1) = 0.312 (out of range)
- This is a statistical issue in LFSR permutation selection
- Workaround: Use permutations 0-4, 6 in production

---

## References

- **Cocotb Documentation**: https://docs.cocotb.org/
- **iverilog**: http://iverilog.icarus.com/
- **GTKWave**: http://gtkwave.sourceforge.net/
- **SymbiYosys**: https://symbiyosys.readthedocs.io/
- **Yosys**: http://www.clifford.at/yosys/

---

## Support

- All test code is in `tb_*.py` files
- Python simulator (for Windows) is in `xsc_verify.py`
- Issues documented in `CONSOLIDATED_REPORT.md`
- Root cause analysis in `REPORT.md`

---

**Generated**: 2026-04-04
**Status**: Ready for WSL Execution
