#!/usr/bin/env python3
"""
Phase-oriented benchmark matrix runner.

Supports multiple software/hardware modes:
  - xsc       : custom ISA path
  - base_ref  : original software-stochastic baseline (-DBASELINE)
  - base_opt  : optimized software-stochastic baseline (-DBASELINE_SWSC_OPT)
  - base_hidden: software-stochastic hidden-policy baseline (-DBASELINE_HIDDEN)
  - det       : deterministic MAC baseline (-DBASELINE_DET)
"""
from __future__ import annotations

import argparse
import csv
import shutil
import subprocess
import sys
import time
from pathlib import Path


GEM5_DIR = Path(__file__).resolve().parent
RESULTS_DIR = GEM5_DIR / "results"
SRC = GEM5_DIR / "benchmark_matrix_gem5.c"

MATRIX_NAMES = [
    "micro_scgen",
    "micro_scdot",
    "micro_scacc",
    "micro_scrd_poll_1",
    "micro_scrd_poll_2",
    "micro_scrd_poll_4",
    "micro_scrd_poll_8",
    "micro_scrd_poll_16",
    "dot_16",
    "dot_64",
    "dot_256",
    "dot_1024",
    "fir_8",
    "fir_16",
    "fir_32",
    "sigmoid",
    "matvec_16",
    "fc_64",
    "fc_128",
    "conv_3x3_8",
    "conv_3x3_16",
    "cnn_mac_chain",
    "tiny_mlp",
    "tiny_cnn",
]


def pick_riscv_gcc() -> str:
    for cand in ("riscv64-linux-gnu-gcc", "riscv64-unknown-elf-gcc"):
        if shutil.which(cand):
            return cand
    return "riscv64-linux-gnu-gcc"


def parse_stats(stats_file: Path) -> dict[str, float]:
    out: dict[str, float] = {}
    if not stats_file.exists():
        return out
    for line in stats_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        p = line.split()
        if len(p) >= 2:
            try:
                out[p[0]] = float(p[1])
            except ValueError:
                pass
    return out


def build_one(gcc: str, bench_id: int, mode: str) -> Path:
    mode_defs = {
        "xsc": [],
        "base_ref": ["-DBASELINE"],
        "base_opt": ["-DBASELINE_SWSC_OPT"],
        "base_hidden": ["-DBASELINE_HIDDEN"],
        "det": ["-DBASELINE_DET"],
    }
    if mode not in mode_defs:
        raise ValueError(f"Unknown mode {mode}")
    elf = GEM5_DIR / f"bench_mat_{bench_id:02d}_{mode}.elf"
    cmd = [
        gcc,
        "-march=rv64gc",
        "-mabi=lp64d",
        "-O3",
        "-static",
        f"-I{GEM5_DIR / 'stubs'}",
        f"-DBENCH_ID={bench_id}",
        *mode_defs[mode],
        str(SRC),
        "-o",
        str(elf),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"Build failed for {elf.name}\n{r.stderr}", file=sys.stderr)
        raise SystemExit(1)
    return elf


def parse_simout_signature(simout: Path) -> str:
    if not simout.exists():
        return ""
    text = simout.read_text(encoding="utf-8", errors="ignore")
    for line in text.splitlines():
        if line.startswith("bench_id=") and "out=" in line:
            return line.strip()
    return ""


def run_one_gem5(gem5_opt: Path, gem5_cfg: Path, elf: Path, outdir: Path) -> dict[str, float | str]:
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(gem5_opt),
        f"--outdir={outdir}",
        str(gem5_cfg),
        "--cmd",
        str(elf),
        "--cpu-type",
        "MinorCPU",
        "--mem-size",
        "512MB",
        "--caches",
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    if p.returncode != 0:
        print(f"WARN gem5 failed for {elf.name} rc={p.returncode}")
    s = parse_stats(outdir / "stats.txt")
    return {
        "cycles": int(s.get("system.cpu.numCycles", 0)),
        "insts": int(s.get("simInsts", 0)),
        "ticks": int(s.get("simTicks", 0)),
        "signature": parse_simout_signature(outdir / "simout"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--no-sim", action="store_true")
    ap.add_argument("--range", nargs=2, type=int, default=[0, len(MATRIX_NAMES) - 1])
    ap.add_argument("--gcc", default=pick_riscv_gcc())
    ap.add_argument(
        "--modes",
        default="xsc,base_ref,base_opt,base_hidden,det",
        help="Comma-separated subset of modes: xsc,base_ref,base_opt,base_hidden,det",
    )
    ap.add_argument(
        "--gem5-opt",
        default="/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/build/RISCV/gem5.opt",
    )
    ap.add_argument(
        "--gem5-config",
        default="/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/configs/deprecated/example/se.py",
    )
    ap.add_argument(
        "--csv",
        default=str(RESULTS_DIR / "benchmark_matrix_v2.csv"),
        help="Output CSV path.",
    )
    ap.add_argument(
        "--allow-missing-toolchain",
        action="store_true",
        help="Do not fail if RISCV GCC or gem5 binary is unavailable.",
    )
    args = ap.parse_args()

    lo = max(0, min(args.range[0], len(MATRIX_NAMES) - 1))
    hi = max(lo, min(args.range[1], len(MATRIX_NAMES) - 1))
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    gem5_opt = Path(args.gem5_opt)
    gem5_cfg = Path(args.gem5_config)
    elf_map: dict[tuple[int, str], Path] = {}

    if not args.no_build and shutil.which(args.gcc) is None:
        if args.allow_missing_toolchain:
            print(f"WARN toolchain missing: {args.gcc}. Proceeding without build.")
            args.no_build = True
        else:
            print(f"ERROR toolchain missing: {args.gcc}", file=sys.stderr)
            raise SystemExit(1)

    if not args.no_build:
        for i in range(lo, hi + 1):
            for mode in modes:
                if mode == "det" and i < 8:
                    continue
                elf_map[(i, mode)] = build_one(args.gcc, i, mode)
                print(f"Built id={i:02d} mode={mode}: {elf_map[(i, mode)].name}")

    rows = []
    legacy_name = {
        "xsc": "xsc",
        "base_ref": "base",
        "base_opt": "base_opt",
        "base_hidden": "base_hidden",
        "det": "det",
    }
    for i in range(lo, hi + 1):
        row: dict[str, object] = {"id": i, "name": MATRIX_NAMES[i]}
        for mode in modes:
            if mode == "det" and i < 8:
                row[f"{mode}_cycles"] = ""
                row[f"{mode}_insts"] = ""
                row[f"out_{mode}"] = ""
                continue
            elf = elf_map.get((i, mode))
            if elf is None:
                preferred = GEM5_DIR / f"bench_mat_{i:02d}_{mode}.elf"
                legacy = GEM5_DIR / f"bench_mat_{i:02d}_{legacy_name[mode]}.elf"
                elf = preferred if preferred.exists() else legacy
            if not elf.exists():
                row[f"{mode}_cycles"] = ""
                row[f"{mode}_insts"] = ""
                row[f"out_{mode}"] = ""
                continue
            row[f"out_{mode}"] = ""
            if args.no_sim:
                row[f"{mode}_cycles"] = ""
                row[f"{mode}_insts"] = ""
                row[f"out_{mode}"] = f"{elf.stat().st_size}:{int(elf.stat().st_mtime)}"
                continue
            if not gem5_opt.exists():
                print("gem5 binary missing, simulation skipped")
                row[f"{mode}_cycles"] = ""
                row[f"{mode}_insts"] = ""
                row[f"out_{mode}"] = f"{elf.stat().st_size}:{int(elf.stat().st_mtime)}"
                continue
            t0 = time.perf_counter()
            metrics = run_one_gem5(
                gem5_opt=gem5_opt,
                gem5_cfg=gem5_cfg,
                elf=elf,
                outdir=RESULTS_DIR / f"v2_{i:02d}_{mode}",
            )
            dt = time.perf_counter() - t0
            row[f"{mode}_cycles"] = metrics["cycles"]
            row[f"{mode}_insts"] = metrics["insts"]
            row[f"out_{mode}"] = str(metrics["signature"])
            print(
                f"Sim id={i:02d} mode={mode} cycles={metrics['cycles']} insts={metrics['insts']} t={dt:.1f}s"
            )

        def ratio(a: str, b: str) -> str:
            ca = row.get(f"{a}_cycles")
            cb = row.get(f"{b}_cycles")
            if not isinstance(ca, int) or not isinstance(cb, int) or cb <= 0:
                return ""
            return f"{ca / cb:.4f}"

        row["speedup_ref_vs_xsc"] = ratio("base_ref", "xsc")
        row["speedup_opt_vs_xsc"] = ratio("base_opt", "xsc")
        row["speedup_hidden_vs_xsc"] = ratio("base_hidden", "xsc")
        row["speedup_ref_vs_opt"] = ratio("base_ref", "base_opt")
        rows.append(row)

    fieldnames = sorted({k for r in rows for k in r.keys()})
    out_csv = Path(args.csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out_csv}")


if __name__ == "__main__":
    main()
