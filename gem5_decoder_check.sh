#!/bin/bash
GEM5='/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v'
OUT='/mnt/c/Users/omdag/OneDrive/Desktop/Xsc/gem5_decoder_check.txt'
{
echo '=== xsc.hh encoding details ==='
cat "$GEM5/src/arch/riscv/insts/xsc.hh"

echo ''
echo '=== xsc.cc functional models ==='
cat "$GEM5/src/arch/riscv/insts/xsc.cc"

echo ''
echo '=== SCWT check ==='
grep -r 'SCWT' "$GEM5/src/arch/riscv/" 2>/dev/null | grep -v '.pyc' | head -10 || echo 'SCWT NOT FOUND'

echo ''
echo '=== decoder wiring ==='
grep -n 'xsc\|SCGEN\|SCDOT\|0x0B\|0x2B' "$GEM5/src/arch/riscv/isa/decoder.isa" 2>/dev/null | head -20 || echo 'decoder.isa NOT FOUND'
grep -rn 'xsc\|SCGEN\|SCDOT' "$GEM5/src/arch/riscv/isa/" 2>/dev/null | grep -v '.pyc' | head -20

echo ''
echo '=== configs: se.py vs fuzzy ==='
ls -la "$GEM5/configs/example/se.py" 2>/dev/null || echo 'se.py missing'
ls "$GEM5/configs/example/fuzzy_"*.py 2>/dev/null | head -15

} 2>&1 | tee "$OUT"
