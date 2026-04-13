#!/bin/bash
# XSC v2 WSL2 Verification Suite - Complete Execution Script
# Run this in your WSL2 Ubuntu terminal

set -e

PROJECT_ROOT="/mnt/c/Users/omdag/OneDrive/Desktop/Xsc"
cd "$PROJECT_ROOT"

echo "=========================================================================="
echo "XSC v2 WSL2 VERIFICATION SUITE"
echo "=========================================================================="
echo ""
echo "Step 1: Create Python virtual environment..."
echo ""

if [ ! -d venv ]; then
    python3 -m venv venv
    echo "[OK] venv created"
else
    echo "[OK] venv already exists"
fi

source venv/bin/activate

echo ""
echo "Step 2: Install dependencies..."
echo ""

pip install --upgrade pip setuptools wheel > /dev/null 2>&1
pip install cocotb cocotb-test pytest numpy scipy matplotlib > /dev/null 2>&1

echo "[OK] All dependencies installed:"
pip list | grep -E "cocotb|pytest|numpy"

echo ""
echo "Step 3: Verify tools..."
echo ""

echo "Python: $(python --version)"
echo "iverilog: $(iverilog -V 2>&1 | head -1)"
echo "yosys: $(yosys -V 2>&1 | head -1)"
echo "cocotb: $(python -c 'import cocotb; print(cocotb.__version__)')"

echo ""
echo "=========================================================================="
echo "Running Verification Tests"
echo "=========================================================================="
echo ""

RESULTS_DIR="$PROJECT_ROOT/verification/results_wsl2"
mkdir -p "$RESULTS_DIR"

# Test 1: Python RTL Simulator
echo "TEST 1: Python RTL Simulator (xsc_verify.py)"
echo "=============================================="
cd "$PROJECT_ROOT/verification"
python xsc_verify.py 2>&1 | tee "$RESULTS_DIR/python_simulator.txt"
PYTHON_PASS=$(grep -c "PASS" "$RESULTS_DIR/python_simulator.txt" || true)
PYTHON_FAIL=$(grep -c "FAIL" "$RESULTS_DIR/python_simulator.txt" || true)
echo ""
echo "Python Test Result: $PYTHON_PASS PASS, $PYTHON_FAIL FAIL"
echo ""

# Test 2-5: Cocotb testbenches
echo "=========================================================================="
echo "Running Cocotb Testbenches (iverilog backend)"
echo "=========================================================================="
echo ""

TESTBENCHES=("sng" "scc" "scdot" "xsc_top")
COCOTB_RESULTS=""

for TB in "${TESTBENCHES[@]}"; do
    echo "TEST: $TB"
    echo "===================="
    cd "$PROJECT_ROOT/verification/cocotb_$TB"

    # Run cocotb with timeout
    if timeout 120 make SIM=icarus 2>&1 | tee "$RESULTS_DIR/cocotb_${TB}.txt"; then
        echo "[PASS] cocotb_${TB} completed successfully"
        COCOTB_RESULTS="${COCOTB_RESULTS}$TB: PASS\n"
    else
        echo "[FAIL] cocotb_${TB} failed or timed out"
        COCOTB_RESULTS="${COCOTB_RESULTS}$TB: FAIL\n"
    fi
    echo ""
done

# Summary
echo "=========================================================================="
echo "EXECUTION SUMMARY"
echo "=========================================================================="
echo ""
echo "Python RTL Simulator: $PYTHON_PASS PASS, $PYTHON_FAIL FAIL"
echo ""
echo "Cocotb Results:"
echo -e "$COCOTB_RESULTS"
echo ""
echo "All results saved to: $RESULTS_DIR/"
echo ""
echo "=========================================================================="
echo "COMPLETE!"
echo "=========================================================================="
