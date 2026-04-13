#!/bin/bash
GEM5="/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v"
RISCV_ISA="$GEM5/src/arch/riscv/isa"

echo "=== Current XSC block in decoder.isa ==="
grep -n "XSC\|scgen\|scdot\|scacc\|scrd\|0x02: decode FUNCT3" \
  "$RISCV_ISA/decoder.isa" | head -30

echo ""
echo "=== Line numbers of XSC block ==="
grep -n "XSC Stochastic\|scgen\|scdot\|scacc\|scrd" \
  "$RISCV_ISA/decoder.isa" | head -20
