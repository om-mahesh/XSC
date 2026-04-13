# XSC v2 Verification Suite - WSL Setup for PowerShell
# Run this script in PowerShell to set up complete verification environment in WSL

Write-Host "=========================================="
Write-Host "XSC v2 Verification Suite - WSL Setup" -ForegroundColor Cyan
Write-Host "=========================================="
Write-Host ""

# Function to run WSL commands with output
function Invoke-WSLCommand {
    param([string]$Command, [string]$Description)
    Write-Host "[*] $Description" -ForegroundColor Yellow
    Write-Host "    Command: $Command"
    wsl -d Ubuntu bash -c $Command 2>&1 | Select-Object -First 20
    Write-Host ""
}

# Step 1: Verify WSL
Write-Host "STEP 1: Verify WSL Installation" -ForegroundColor Green
wsl --list --verbose
Write-Host ""

# Step 2: Check Python
Write-Host "STEP 2: Check Python in WSL" -ForegroundColor Green
Invoke-WSLCommand "python3 --version" "Python version check"

# Step 3: Install iverilog (runs in background)
Write-Host "STEP 3: Install iverilog (System Verilog Simulator)" -ForegroundColor Green
Write-Host "[*] This will take 2-5 minutes - running in background..."
$iverilogJob = wsl -d Ubuntu bash -c "sudo apt-get update -qq && sudo apt-get install -y -qq iverilog vvp 2>&1 && echo 'iverilog installed'" 2>&1
Write-Host "    Installation progress running..."
Write-Host ""

# Step 4: Install Python packages
Write-Host "STEP 4: Install Python Verification Packages" -ForegroundColor Green
Write-Host "[*] Installing: cocotb, cocotb-test, pytest"
Invoke-WSLCommand "pip3 install --upgrade pip -q && pip3 list | grep -E '(cocotb|pytest)'" "Current packages"

Write-Host "[*] Running pip install (background)..."
$pipJob = wsl -d Ubuntu bash -c "pip3 install -q cocotb cocotb-test pytest 2>&1" 2>&1
Write-Host "    pip packages installing..."
Write-Host ""

# Step 5: Prepare verification files
Write-Host "STEP 5: Prepare Verification Files" -ForegroundColor Green
Write-Host "[*] Creating WSL directory for verification files..."
wsl -d Ubuntu bash -c "mkdir -p ~/xsc_verification && echo 'Directory created'"
Write-Host ""

# Step 6: Copy files
Write-Host "STEP 6: Copy Verification Files to WSL" -ForegroundColor Green
$verificationPath = "C:\Users\omdag\OneDrive\Desktop\Xsc\verification"
Write-Host "[*] Copying from: $verificationPath"
Write-Host "[*] Destination: ~/xsc_verification"

Get-ChildItem -Path $verificationPath -Filter "tb_*.py" | ForEach-Object {
    $file = $_.FullName
    $fileName = $_.Name
    Write-Host "    Copying $fileName..."
    wsl -d Ubuntu bash -c "cp '/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification/$fileName' ~/xsc_verification/"
}

Write-Host "[*] Copying support files..."
Copy-Item -Path "$verificationPath/xsc_verify.py" -Destination "\\wsl$\Ubuntu\home\$env:USERNAME\xsc_verification\" -Force -ErrorAction SilentlyContinue
Copy-Item -Path "$verificationPath/include" -Destination "\\wsl$\Ubuntu\home\$env:USERNAME\xsc_verification\" -Recurse -Force -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "=========================================="
Write-Host "Setup Configuration Complete!" -ForegroundColor Green
Write-Host "=========================================="
Write-Host ""

# Step 7: Provide next steps
Write-Host "NEXT STEPS:" -ForegroundColor Cyan
Write-Host ""
Write-Host "1. Wait for background installation to complete (2-5 minutes)"
Write-Host "   The apt-get update and pip install are running in background"
Write-Host ""
Write-Host "2. Open WSL terminal:"
Write-Host "   wsl -d Ubuntu"
Write-Host ""
Write-Host "3. Enter verification directory:"
Write-Host "   cd ~/xsc_verification"
Write-Host ""
Write-Host "4. Run individual cocotb tests:"
Write-Host "   pytest tb_sng_unit.py -v --tb=short"
Write-Host "   pytest tb_scc_monitor.py -v --tb=short"
Write-Host "   pytest tb_scdot_unit.py -v --tb=short"
Write-Host "   pytest tb_xsc_top.py -v --tb=short"
Write-Host ""
Write-Host "5. Or run all tests at once:"
Write-Host "   pytest tb_*.py -v"
Write-Host ""
Write-Host "6. View generated waveforms (VCD format):"
Write-Host "   gtkwave tb_sng_unit.vcd &"
Write-Host "   gtkwave tb_scc_monitor.vcd &"
Write-Host ""
Write-Host "=========================================="
Write-Host ""
