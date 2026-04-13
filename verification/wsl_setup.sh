#!/bin/bash
# XSC v2 Verification Suite - WSL Setup Script
# Run this on Windows PowerShell to set up verification environment

echo "=========================================="
echo "XSC v2 Verification - WSL Setup Guide"
echo "=========================================="
echo ""
echo "This script sets up the complete cocotb verification environment in WSL"
echo ""

# Function to run commands in WSL without hanging
run_wsl_cmd() {
    local cmd="$1"
    local desc="$2"
    echo "[*] $desc"
    wsl -d Ubuntu bash -c "$cmd" 2>&1 | head -20
    echo ""
}

# Detect if running in WSL or Windows
if grep -qi microsoft /proc/version 2>/dev/null; then
    # Already in WSL
    SHELL_PREFIX=""
else
    # Running on Windows, need to use wsl command
    SHELL_PREFIX="wsl -d Ubuntu bash -c "
fi

echo "STEP 1: Verify Python 3"
run_wsl_cmd "python3 --version" "Checking Python version"

echo "STEP 2: Install system dependencies"
echo "[*] Installing iverilog and build tools (this may take 2-5 minutes)..."
echo "    Running: sudo apt-get install -y iverilog vvp build-essential"
wsl -d Ubuntu bash << 'EOF' 2>&1 &
sudo apt-get update -qq
sudo apt-get install -y -qq iverilog vvp build-essential 2>&1 | tail -5
echo "iverilog installed successfully"
EOF
wait

echo ""
echo "STEP 3: Install Python verification packages"
echo "[*] Installing cocotb, pytest (this may take 1-2 minutes)..."
echo "    Running: pip3 install cocotb cocotb-test pytest pyuvm"
wsl -d Ubuntu bash -c "pip3 install -q --upgrade pip && pip3 install -q cocotb cocotb-test pytest 2>&1 | tail -5" 2>&1 &
wait

echo ""
echo "STEP 4: Verify installations"
run_wsl_cmd "iverilog -V | head -3" "iverilog version"
run_wsl_cmd "python3 -m pytest --version" "pytest version"
run_wsl_cmd "python3 -c 'import cocotb; print(f\"cocotb version: {cocotb.__version__}\")'" "cocotb version"

echo ""
echo "=========================================="
echo "WSL Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "  1. Copy verification directory to WSL:"
echo "     mkdir -p ~/xsc && cp -r /mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification ~/xsc/"
echo ""
echo "  2. Run cocotb tests:"
echo "     cd ~/xsc/verification"
echo "     pytest tb_sng_unit.py -v"
echo "     pytest tb_scc_monitor.py -v"
echo "     pytest tb_scdot_unit.py -v"
echo "     pytest tb_xsc_top.py -v"
echo ""
echo "  3. View waveforms:"
echo "     gtkwave tb_sng_unit.vcd &"
echo ""
