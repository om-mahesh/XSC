#!/bin/bash
GEM5='/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v'

echo '=== gem5.opt smoke test ==='
"$GEM5/build/RISCV/gem5.opt" --version 2>&1 | head -3

echo ''
echo '=== XSC decoder patches ==='
grep -r 'SCGEN\|SCDOT\|SCACC\|SCRD\|SCWT\|custom_0\|custom0' "$GEM5/src/arch/riscv/" 2>/dev/null | grep -v '.pyc' | grep -v Binary | head -20 || echo 'NO XSC PATCHES'

echo ''
echo '=== configs directory ==='
ls "$GEM5/configs/example/" | head -10
