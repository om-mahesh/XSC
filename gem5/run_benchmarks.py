#!/usr/bin/env python3
"""
run_benchmarks.py — XSC gem5 Benchmark Runner
=============================================
Builds XSC and baseline RISC-V ELFs, runs them in gem5 SE mode,
extracts performance statistics, and writes a CSV + prints a table.

Outputs:
  results/xsc_perf.csv     — raw stats (SW-SC, Det MAC, Det+O3/unroll, XSC)
  results/xsc_perf.txt     — human-readable table

Usage:
  python3 run_benchmarks.py              # run all benchmarks
  python3 run_benchmarks.py --no-build  # skip compile, only simulate
  python3 run_benchmarks.py --no-sim    # skip gem5, only parse existing stats

Equivalent wrapper: ../benchmarks/run_table3.sh

Single ELF with Fuzzy L1 config (MinorCPU + SEWorkload):
  (cd fuzzy_risc_v && ./build/RISCV/gem5.opt --outdir=m5out-x \\
    configs/example/fuzzy_riscv_config.py --binary /path/to/prog.elf)

Standard SE (deprecated se.py) — MinorCPU requires --caches:
  (cd fuzzy_risc_v && ./build/RISCV/gem5.opt configs/deprecated/example/se.py \\
    --cmd=/path/to/prog.elf --cpu-type=MinorCPU --caches --mem-size=512MB)
"""

import subprocess
import os
import re
import csv
import sys
import argparse
from pathlib import Path

# -----------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------
GEM5_OPT    = '/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/build/RISCV/gem5.opt'
GEM5_CONFIG = '/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/configs/deprecated/example/se.py'
GEM5_DIR    = Path(__file__).parent          # same dir as this script
RESULTS_DIR = GEM5_DIR / 'results'

def _pick_riscv_gcc():
    for cand in ('riscv64-linux-gnu-gcc', 'riscv64-unknown-elf-gcc'):
        try:
            subprocess.run([cand, '--version'], capture_output=True, check=True, timeout=5)
            return cand
        except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
            continue
    return 'riscv64-linux-gnu-gcc'

RISCV_GCC = _pick_riscv_gcc()

CFLAGS_COMMON = [
    '-march=rv64gc', '-mabi=lp64d', '-O2', '-static',
    f'-I{GEM5_DIR}/stubs'   # provides gnu/stubs-lp64.h stub
]

# MinorCPU matches fuzzy_riscv_config.py / in-order core used in the paper setup.
# gem5 requires cache hierarchy for MinorCPU (fatal without --caches).
GEM5_FLAGS = [
    '--cpu-type', 'MinorCPU',
    '--mem-size', '512MB',
    '--caches',
]

BENCHMARKS = [
    {
        'name':     'FIR-16',
        'src':      'fir16_gem5.c',
        'xsc_elf':  'fir16_xsc_gem5.elf',
        'base_elf': 'fir16_base_gem5.elf',
        'det_elf':  'fir16_det_gem5.elf',
        'detv_elf': 'fir16_detvec_gem5.elf',
    },
    {
        'name':     'Sigmoid',
        'src':      'sigmoid_gem5.c',
        'xsc_elf':  'sigmoid_xsc_gem5.elf',
        'base_elf': 'sigmoid_base_gem5.elf',
        'det_elf':  'sigmoid_det_gem5.elf',
        'detv_elf': 'sigmoid_detvec_gem5.elf',
    },
    {
        'name':     'CNN-MAC',
        'src':      'cnn_mac_gem5.c',
        'xsc_elf':  'cnn_mac_xsc_gem5.elf',
        'base_elf': 'cnn_mac_base_gem5.elf',
        'det_elf':  'cnn_mac_det_gem5.elf',
        'detv_elf': 'cnn_mac_detvec_gem5.elf',
    },
]

# Tighter scalar MAC (-O2); ILP / unroll-friendly (-O3) as SIMD-style stand-in on MinorCPU (scalar ISA).
CFLAGS_DET = list(CFLAGS_COMMON)
CFLAGS_DET_VEC = list(CFLAGS_COMMON) + ['-O3', '-funroll-loops', '-fomit-frame-pointer']

# -----------------------------------------------------------------------
# Build
# -----------------------------------------------------------------------
def build_benchmarks():
    print('=== [1/3] Building benchmarks ===')
    os.chdir(GEM5_DIR)
    for bm in BENCHMARKS:
        src = bm['src']

        # XSC version
        cmd_xsc = [RISCV_GCC] + CFLAGS_COMMON + [src, '-o', bm['xsc_elf']]
        print(f"  CC {bm['xsc_elf']}: ", end='', flush=True)
        r = subprocess.run(cmd_xsc, capture_output=True, text=True)
        if r.returncode:
            print(f'FAILED\n{r.stderr}')
            sys.exit(1)
        print('OK')

        # Baseline (SW-SC, no XSC instructions)
        cmd_base = [RISCV_GCC] + CFLAGS_COMMON + ['-DBASELINE', src, '-o', bm['base_elf']]
        print(f"  CC {bm['base_elf']}: ", end='', flush=True)
        r = subprocess.run(cmd_base, capture_output=True, text=True)
        if r.returncode:
            print(f'FAILED\n{r.stderr}')
            sys.exit(1)
        print('OK')

        # Deterministic MAC, same loop nests (structurally matched DSP baseline)
        cmd_det = [RISCV_GCC] + CFLAGS_DET + ['-DBASELINE_DET', src, '-o', bm['det_elf']]
        print(f"  CC {bm['det_elf']}: ", end='', flush=True)
        r = subprocess.run(cmd_det, capture_output=True, text=True)
        if r.returncode:
            print(f'FAILED\n{r.stderr}')
            sys.exit(1)
        print('OK')

        # Same, compiled for ILP/unrolling (proxy for SIMD / wide-issue MAC on this core)
        cmd_dv = [RISCV_GCC] + CFLAGS_DET_VEC + ['-DBASELINE_DET_VEC', src, '-o', bm['detv_elf']]
        print(f"  CC {bm['detv_elf']}: ", end='', flush=True)
        r = subprocess.run(cmd_dv, capture_output=True, text=True)
        if r.returncode:
            print(f'FAILED\n{r.stderr}')
            sys.exit(1)
        print('OK')

# -----------------------------------------------------------------------
# Run gem5 one benchmark
# -----------------------------------------------------------------------
def run_gem5(elf_path, out_dir):
    """Return (stdout, stderr) from gem5 SE run."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        GEM5_OPT,
        f'--outdir={out_dir}',
        GEM5_CONFIG,
        '--cmd', str(elf_path),
    ] + GEM5_FLAGS
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    return r.stdout, r.stderr, out_dir / 'stats.txt'

# -----------------------------------------------------------------------
# Parse gem5 stats.txt
# -----------------------------------------------------------------------
def parse_stats(stats_file):
    stats = {}
    if not Path(stats_file).exists():
        return stats
    with open(stats_file) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split()
            if len(parts) >= 2:
                key = parts[0]
                try:
                    stats[key] = float(parts[1])
                except ValueError:
                    stats[key] = parts[1]
    return stats

# Keys we care about
SIM_TICKS_KEY   = 'simTicks'
INST_COUNT_KEY  = 'simInsts'
CPI_KEY         = 'system.cpu.cpi'
NUM_CYCLES_KEY  = 'system.cpu.numCycles'

def extract_metrics(stats):
    ticks = stats.get(SIM_TICKS_KEY, 0)
    insts = stats.get(INST_COUNT_KEY, 0)
    cpi   = stats.get(CPI_KEY, 0)
    cycles = stats.get(NUM_CYCLES_KEY, 0)
    # Count XSC instructions by searching stats for our custom counter
    # (Since we used a static counter in xsc.cc, gem5 won't expose it in stats.txt
    #  by default — estimate from instruction diff between XSC and baseline runs)
    return {
        'ticks': int(ticks),
        'cycles': int(cycles),
        'insts': int(insts),
        'cpi':   float(cpi),
    }

# -----------------------------------------------------------------------
# Main simulation loop
# -----------------------------------------------------------------------
def run_simulations():
    print('\n=== [2/3] Running gem5 simulations ===')
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results = []

    for bm in BENCHMARKS:
        name = bm['name']
        xsc_elf  = GEM5_DIR / bm['xsc_elf']
        base_elf = GEM5_DIR / bm['base_elf']

        # --- XSC run ---
        print(f"  [{name}] XSC run ... ", end='', flush=True)
        xsc_out = RESULTS_DIR / f'{name.lower().replace("-","_")}_xsc'
        try:
            _, stderr, stats_f = run_gem5(xsc_elf, xsc_out)
            xsc_stats = extract_metrics(parse_stats(stats_f))
            print(f"OK  ({xsc_stats['cycles']:,} cycles, {xsc_stats['insts']:,} insts)")
        except subprocess.TimeoutExpired:
            print('TIMEOUT')
            xsc_stats = {'ticks': 0, 'cycles': 0, 'insts': 0, 'cpi': 0}
        except Exception as e:
            print(f'ERROR: {e}')
            xsc_stats = {'ticks': 0, 'cycles': 0, 'insts': 0, 'cpi': 0}

        # --- Baseline run (SW-SC) ---
        print(f"  [{name}] Baseline (SW-SC) ... ", end='', flush=True)
        base_out = RESULTS_DIR / f'{name.lower().replace("-","_")}_base'
        try:
            _, stderr, stats_f = run_gem5(base_elf, base_out)
            base_stats = extract_metrics(parse_stats(stats_f))
            print(f"OK  ({base_stats['cycles']:,} cycles, {base_stats['insts']:,} insts)")
        except subprocess.TimeoutExpired:
            print('TIMEOUT')
            base_stats = {'ticks': 0, 'cycles': 0, 'insts': 0, 'cpi': 0}
        except Exception as e:
            print(f'ERROR: {e}')
            base_stats = {'ticks': 0, 'cycles': 0, 'insts': 0, 'cpi': 0}

        def _run_label(elf, label, slug):
            print(f"  [{name}] {label} ... ", end='', flush=True)
            out = RESULTS_DIR / slug
            try:
                _, _, stats_f = run_gem5(elf, out)
                st = extract_metrics(parse_stats(stats_f))
                print(f"OK  ({st['cycles']:,} cyc.)")
                return st
            except Exception as e:
                print(f'ERROR: {e}')
                return {'ticks': 0, 'cycles': 0, 'insts': 0, 'cpi': 0}

        det_elf = GEM5_DIR / bm['det_elf']
        detv_elf = GEM5_DIR / bm['detv_elf']
        _slug = name.lower().replace('-', '_')
        det_stats = _run_label(det_elf, 'Det MAC (-O2)', f'{_slug}_det')
        detv_stats = _run_label(detv_elf, 'Det MAC (-O3 unroll)', f'{_slug}_detvec')

        # Speedup (core cycles — comparable across configs at fixed CPU clock)
        speedup = (base_stats['cycles'] / xsc_stats['cycles']
                   if xsc_stats['cycles'] > 0 else 0.0)
        inst_red = (1 - xsc_stats['insts'] / base_stats['insts']
                    if base_stats['insts'] > 0 else 0.0)
        xsc_inst_est = int(base_stats['insts'] - xsc_stats['insts'])

        def _ratio_xsc_over(den_cyc):
            """Cycles XSC uses per cycle of deterministic baseline (>1 means XSC slower)."""
            return (xsc_stats['cycles'] / den_cyc if den_cyc > 0 else 0.0)

        results.append({
            'benchmark':      name,
            'base_ticks':     base_stats['ticks'],
            'xsc_ticks':      xsc_stats['ticks'],
            'base_cycles':    base_stats['cycles'],
            'xsc_cycles':     xsc_stats['cycles'],
            'det_cycles':     det_stats['cycles'],
            'detvec_cycles':  detv_stats['cycles'],
            'base_insts':     base_stats['insts'],
            'xsc_insts':      xsc_stats['insts'],
            'xsc_inst_est':   xsc_inst_est,
            'base_cpi':       base_stats['cpi'],
            'xsc_cpi':        xsc_stats['cpi'],
            'speedup':        speedup,
            'inst_reduction': inst_red * 100,
            'xsc_over_det':   _ratio_xsc_over(det_stats['cycles']),
            'xsc_over_detv':  _ratio_xsc_over(detv_stats['cycles']),
            'det_insts':      det_stats['insts'],
            'detv_insts':     detv_stats['insts'],
        })

    return results

# -----------------------------------------------------------------------
# Output
# -----------------------------------------------------------------------
def write_csv(results):
    csv_path = RESULTS_DIR / 'xsc_perf.csv'
    with open(csv_path, 'w', newline='') as f:
        fieldnames = list(results[0].keys()) if results else []
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f'\n  CSV written: {csv_path}')

def print_table(results):
    print('\n=== [3/3] XSC Performance Results ===')
    print()
    hdr = (f"{'Benchmark':<12} {'SC-sw cyc':>12} {'det cyc':>10} {'detv cyc':>10} "
           f"{'XSC cyc':>10} {'Spd SC':>8} {'XSC/det':>8} {'XSC/detv':>9}")
    print(hdr)
    print('-' * len(hdr))
    for r in results:
        print(f"{r['benchmark']:<12} "
              f"{r['base_cycles']:>12,} "
              f"{r['det_cycles']:>10,} "
              f"{r['detvec_cycles']:>10,} "
              f"{r['xsc_cycles']:>10,} "
              f"{r['speedup']:>7.2f}x "
              f"{r['xsc_over_det']:>7.2f}x "
              f"{r['xsc_over_detv']:>8.2f}x")
    print('  XSC/det: cycles(XSC)/cycles(det-MAC) (>1 means XSC slower than deterministic MAC).')
    print()

    # Write human-readable copy
    txt_path = RESULTS_DIR / 'xsc_perf.txt'
    with open(txt_path, 'w') as f:
        f.write(hdr + '\n' + '-' * len(hdr) + '\n')
        for r in results:
            f.write(f"{r['benchmark']:<12} "
                    f"{r['base_cycles']:>12,} "
                    f"{r['det_cycles']:>10,} "
                    f"{r['detvec_cycles']:>10,} "
                    f"{r['xsc_cycles']:>10,} "
                    f"{r['speedup']:>7.2f}x "
                    f"{r['xsc_over_det']:>7.2f}x "
                    f"{r['xsc_over_detv']:>8.2f}x\n")
    print(f'  Text table: {txt_path}')

# -----------------------------------------------------------------------
# Entry
# -----------------------------------------------------------------------
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-build', action='store_true')
    parser.add_argument('--no-sim',   action='store_true')
    args = parser.parse_args()

    if not args.no_build:
        build_benchmarks()

    if not args.no_sim:
        results = run_simulations()
    else:
        # Parse existing stats
        results = []
        for bm in BENCHMARKS:
            results.append({'benchmark': bm['name'],
                            'base_ticks':0,'xsc_ticks':0,
                            'base_cycles':0,'xsc_cycles':0,
                            'det_cycles':0,'detvec_cycles':0,
                            'base_insts':0,'xsc_insts':0,
                            'xsc_inst_est':0,
                            'base_cpi':0,'xsc_cpi':0,
                            'speedup':0,'inst_reduction':0,
                            'xsc_over_det':0,'xsc_over_detv':0,
                            'det_insts':0,'detv_insts':0})

    if results:
        write_csv(results)
        print_table(results)
