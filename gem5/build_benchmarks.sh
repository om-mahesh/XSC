#!/usr/bin/env bash
# build_benchmarks.sh — Build XSC and baseline gem5 RISC-V ELFs
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
GCC=riscv64-linux-gnu-gcc
# lp64d required: installed libc was built with double-float ABI
FLAGS="-march=rv64gc -mabi=lp64d -O2 -static -I${DIR}/stubs"

cd "$DIR"
echo "[1/6] Building fir16_xsc_gem5.elf ..."
$GCC $FLAGS -o fir16_xsc_gem5.elf fir16_gem5.c

echo "[2/6] Building fir16_base_gem5.elf ..."
$GCC $FLAGS -DBASELINE -o fir16_base_gem5.elf fir16_gem5.c

echo "[3/6] Building sigmoid_xsc_gem5.elf ..."
$GCC $FLAGS -o sigmoid_xsc_gem5.elf sigmoid_gem5.c

echo "[4/6] Building sigmoid_base_gem5.elf ..."
$GCC $FLAGS -DBASELINE -o sigmoid_base_gem5.elf sigmoid_gem5.c

echo "[5/6] Building cnn_mac_xsc_gem5.elf ..."
$GCC $FLAGS -o cnn_mac_xsc_gem5.elf cnn_mac_gem5.c

echo "[6/6] Building cnn_mac_base_gem5.elf ..."
$GCC $FLAGS -DBASELINE -o cnn_mac_base_gem5.elf cnn_mac_gem5.c

echo ""
echo "ALL BENCHMARKS BUILT OK"
ls -lh ./*.elf
