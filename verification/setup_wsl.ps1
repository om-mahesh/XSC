Write-Host "XSC v2 - WSL Verification Setup" -ForegroundColor Cyan

# Get real WSL username
$wslUser = (wsl -d Ubuntu bash -c "whoami").Trim()
Write-Host "WSL username: $wslUser" -ForegroundColor Yellow

# Install system tools - synchronous, with real error checking
Write-Host "`n[1/4] Installing iverilog and yosys..." -ForegroundColor Green
wsl -d Ubuntu bash -c "sudo apt-get update -qq && sudo apt-get install -y iverilog yosys gtkwave && echo 'TOOLS_OK'"
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: apt install" -ForegroundColor Red; exit 1 }

# Install Python packages
Write-Host "`n[2/4] Installing Python packages..." -ForegroundColor Green
wsl -d Ubuntu bash -c "pip3 install cocotb cocotb-test pytest numpy scipy matplotlib && echo 'PIP_OK'"
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: pip install" -ForegroundColor Red; exit 1 }

# Verify installations
Write-Host "`n[3/4] Verifying installations..." -ForegroundColor Green
wsl -d Ubuntu bash -c "iverilog -V 2>&1 | head -1"
wsl -d Ubuntu bash -c "python3 -c 'import cocotb; print(\"cocotb:\", cocotb.__version__)'"
wsl -d Ubuntu bash -c "yosys --version 2>&1 | head -1"

# Copy project files
Write-Host "`n[4/4] Copying project files to WSL..." -ForegroundColor Green
$winPath = "C:\Users\omdag\OneDrive\Desktop\Xsc"
$wslDest = "/home/$wslUser/xsc"

wsl -d Ubuntu bash -c "mkdir -p $wslDest/rtl $wslDest/verification $wslDest/synth"

# Copy RTL
Get-ChildItem "$winPath\rtl" -Filter "*.sv" -ErrorAction SilentlyContinue | ForEach-Object {
    wsl -d Ubuntu bash -c "cp '/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl/$($_.Name)' $wslDest/rtl/"
    Write-Host "  Copied rtl/$($_.Name)"
}
Get-ChildItem "$winPath\rtl" -Filter "*.v" -ErrorAction SilentlyContinue | ForEach-Object {
    wsl -d Ubuntu bash -c "cp '/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/rtl/$($_.Name)' $wslDest/rtl/"
    Write-Host "  Copied rtl/$($_.Name)"
}

# Copy verification
Get-ChildItem "$winPath\verification" -ErrorAction SilentlyContinue | ForEach-Object {
    wsl -d Ubuntu bash -c "cp '/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/verification/$($_.Name)' $wslDest/verification/" 2>&1
}
Write-Host "  Copied verification files"

Write-Host "`nSetup complete. Now run:" -ForegroundColor Cyan
Write-Host "  wsl -d Ubuntu"
Write-Host "  cd ~/xsc"
Write-Host "  bash run_all_tests.sh"