#!/usr/bin/env python3
"""
run_benchmark_matrix.py — Build and (optionally) run the full gem5 benchmark matrix
defined in benchmark_matrix_ids.h / benchmark_matrix_gem5.c.

Produces results/benchmark_matrix.csv: per workload, XSC and software stochastic
baseline cycles; AI-tier rows (id $\ge$ 17) also include a deterministic unipolar
MAC baseline (\texttt{-DBASELINE_DET}, same trip counts).

Usage:
  python3 run_benchmark_matrix.py
  python3 run_benchmark_matrix.py --no-sim --no-build
  python3 run_benchmark_matrix.py --range 0 7        # instruction tier only
"""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg: str) -> None:
    print(f"[{_ts()}] {msg}", flush=True)

GEM5_DIR = Path(__file__).resolve().parent
RESULTS_DIR = GEM5_DIR / "results"

# Prefer same defaults as run_benchmarks.py
GEM5_OPT = Path("/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/build/RISCV/gem5.opt")
GEM5_CONFIG = Path(
    "/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/configs/deprecated/example/se.py"
)

CFLAGS_COMMON = [
    "-march=rv64gc",
    "-mabi=lp64d",
    "-O2",
    "-static",
    f"-I{GEM5_DIR}/stubs",
]

GEM5_FLAGS = [
    "--cpu-type",
    "MinorCPU",
    "--mem-size",
    "512MB",
    "--caches",
]

MATRIX_NAMES = [
    # A
    "micro_scgen",
    "micro_scdot",
    "micro_scacc",
    "micro_scrd_poll_1",
    "micro_scrd_poll_2",
    "micro_scrd_poll_4",
    "micro_scrd_poll_8",
    "micro_scrd_poll_16",
    # B
    "dot_16",
    "dot_64",
    "dot_256",
    "dot_1024",
    "fir_8",
    "fir_16",
    "fir_32",
    "sigmoid",
    "matvec_16",
    # C
    "fc_64",
    "fc_128",
    "conv_3x3_8",
    "conv_3x3_16",
    "cnn_mac_chain",
    "tiny_mlp",
    "tiny_cnn",
]


def _pick_riscv_gcc():
    for cand in ("riscv64-linux-gnu-gcc", "riscv64-unknown-elf-gcc"):
        try:
            subprocess.run(
                [cand, "--version"],
                capture_output=True,
                check=True,
                timeout=5,
            )
            return cand
        except (
            FileNotFoundError,
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
        ):
            continue
    return "riscv64-linux-gnu-gcc"


RISCV_GCC = _pick_riscv_gcc()
SRC = GEM5_DIR / "benchmark_matrix_gem5.c"

# Same trip counts as stochastic baseline, but uint8$\times$uint8 MAC + accumulate
# (see benchmark_matrix_gem5.c).
AI_TIER_LO = 17


def build_one(bench_id: int, gcc: str) -> tuple[Path, Path, Path | None]:
    stem = f"bench_mat_{bench_id:02d}"
    xsc_elf = GEM5_DIR / f"{stem}_xsc.elf"
    base_elf = GEM5_DIR / f"{stem}_base.elf"
    det_elf: Path | None = None
    builds: list[tuple[Path, list[str]]] = [
        (xsc_elf, []),
        (base_elf, ["-DBASELINE"]),
    ]
    if bench_id >= AI_TIER_LO:
        det_elf = GEM5_DIR / f"{stem}_det.elf"
        builds.append((det_elf, ["-DBASELINE_DET"]))
    for exe, defs in builds:
        cmd = (
            [gcc]
            + CFLAGS_COMMON
            + defs
            + [f"-DBENCH_ID={bench_id}", str(SRC), "-o", str(exe)]
        )
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"FAILED {exe}:\n{r.stderr}", file=sys.stderr)
            sys.exit(1)
    return xsc_elf, base_elf, det_elf


def run_gem5(elf_path: Path, out_dir: Path, label: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(GEM5_OPT),
        f"--outdir={out_dir}",
        str(GEM5_CONFIG),
        "--cmd",
        str(elf_path),
    ] + GEM5_FLAGS
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    dt = time.perf_counter() - t0
    if r.returncode != 0:
        log(f"WARNING gem5 exit {r.returncode} for {label} ({elf_path.name})")
        if r.stderr:
            log(f"stderr (tail): {r.stderr[-800:]}")
    stats_path = out_dir / "stats.txt"
    log(f"    gem5 {label}: {dt:.1f}s wall, stats={stats_path.exists()}")
    return stats_path


def parse_stats(stats_file: Path) -> dict:
    stats = {}
    if not stats_file.exists():
        return stats
    for line in stats_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            try:
                stats[parts[0]] = float(parts[1])
            except ValueError:
                stats[parts[0]] = parts[1]
    return stats


def extract_metrics(stats: dict) -> dict:
    return {
        "ticks": int(stats.get("simTicks", 0)),
        "cycles": int(stats.get("system.cpu.numCycles", 0)),
        "insts": int(stats.get("simInsts", 0)),
        "cpi": float(stats.get("system.cpu.cpi", 0.0)),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--no-sim", action="store_true")
    ap.add_argument("--range", nargs=2, type=int, metavar=("LO", "HI"))
    ap.add_argument("--gcc", default=RISCV_GCC)
    ap.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print per-config cycles/instructions and CPI",
    )
    args = ap.parse_args()

    lo, hi = (0, len(MATRIX_NAMES) - 1)
    if args.range:
        lo, hi = args.range
        lo = max(0, lo)
        hi = min(len(MATRIX_NAMES) - 1, hi)

    if not SRC.exists():
        print(f"Missing {SRC}", file=sys.stderr)
        sys.exit(1)

    if not args.no_build:
        log(f"Building benchmark_matrix IDs [{lo}..{hi}] with {args.gcc}")
        for i in range(lo, hi + 1):
            build_one(i, args.gcc)
            extra = " + _det.elf" if i >= AI_TIER_LO else ""
            log(f"  ELF OK bench_mat_{i:02d}_xsc.elf + _base.elf{extra}")

    rows = []
    if not args.no_sim:
        if not GEM5_OPT.exists():
            print(
                f"gem5 not found at {GEM5_OPT} — skipping simulation "
                "(build artifacts only).",
                file=sys.stderr,
            )
        else:
            n_var = sum(1 for i in range(lo, hi + 1) if i >= AI_TIER_LO)
            n_pair = (hi - lo + 1) - n_var
            log(
                f"gem5 SE: MinorCPU + caches, config={GEM5_CONFIG.name}, "
                f"{hi - lo + 1} workloads "
                f"({n_pair}×2 + {n_var}×3 sims: XSC + SW-SC"
                f"{', + det-MAC' if n_var else ''})"
            )
            RESULTS_DIR.mkdir(parents=True, exist_ok=True)
            nwrk = hi - lo + 1
            for ni, i in enumerate(range(lo, hi + 1), start=1):
                name = MATRIX_NAMES[i]
                xsc_elf = GEM5_DIR / f"bench_mat_{i:02d}_xsc.elf"
                base_elf = GEM5_DIR / f"bench_mat_{i:02d}_base.elf"
                det_elf = GEM5_DIR / f"bench_mat_{i:02d}_det.elf"
                log(f"Workload {ni}/{nwrk} (id={i}) {name} — start")
                t_pair = time.perf_counter()
                xsc_out = extract_metrics(
                    parse_stats(
                        run_gem5(
                            xsc_elf,
                            RESULTS_DIR / f"bm_{i:02d}_xsc",
                            f"{name}-xsc",
                        )
                    )
                )
                base_out = extract_metrics(
                    parse_stats(
                        run_gem5(
                            base_elf,
                            RESULTS_DIR / f"bm_{i:02d}_base",
                            f"{name}-baseline",
                        )
                    )
                )
                det_out = {"cycles": 0, "insts": 0, "cpi": 0.0}
                if i >= AI_TIER_LO and det_elf.is_file():
                    det_out = extract_metrics(
                        parse_stats(
                            run_gem5(
                                det_elf,
                                RESULTS_DIR / f"bm_{i:02d}_det",
                                f"{name}-det-mac",
                            )
                        )
                    )
                if args.verbose:
                    log(
                        f"    XSC:   {xsc_out['cycles']:,} cyc, "
                        f"{xsc_out['insts']:,} inst, CPI={xsc_out['cpi']:.3f}"
                    )
                    log(
                        f"    Base: {base_out['cycles']:,} cyc, "
                        f"{base_out['insts']:,} inst, CPI={base_out['cpi']:.3f}"
                    )
                    if i >= AI_TIER_LO:
                        log(
                            f"    Det:  {det_out['cycles']:,} cyc, "
                            f"{det_out['insts']:,} inst, CPI={det_out['cpi']:.3f}"
                        )
                sp = (
                    base_out["cycles"] / xsc_out["cycles"]
                    if xsc_out["cycles"] > 0
                    else 0.0
                )
                ir = (
                    (1.0 - xsc_out["insts"] / base_out["insts"]) * 100
                    if base_out["insts"] > 0
                    else 0.0
                )
                spd_det = (
                    (det_out["cycles"] / xsc_out["cycles"])
                    if i >= AI_TIER_LO and det_out["cycles"] > 0 and xsc_out["cycles"] > 0
                    else 0.0
                )
                sw_vs_det = (
                    (base_out["cycles"] / det_out["cycles"])
                    if i >= AI_TIER_LO and det_out["cycles"] > 0
                    else 0.0
                )
                row = {
                    "id": i,
                    "name": name,
                    "base_cycles": base_out["cycles"],
                    "xsc_cycles": xsc_out["cycles"],
                    "det_cycles": det_out["cycles"] if i >= AI_TIER_LO else "",
                    "base_insts": base_out["insts"],
                    "xsc_insts": xsc_out["insts"],
                    "det_insts": det_out["insts"] if i >= AI_TIER_LO else "",
                    "speedup": round(sp, 3),
                    "speedup_vs_det_mac": round(spd_det, 3) if i >= AI_TIER_LO else "",
                    "sw_sc_overhead_vs_det": round(sw_vs_det, 3) if i >= AI_TIER_LO else "",
                    "inst_reduction_pct": round(ir, 2),
                }
                rows.append(row)
                pair_dt = time.perf_counter() - t_pair
                msg = (
                    f"Workload {ni}/{nwrk} {name} — SW-SC/XSC={rows[-1]['speedup']:.2f}× "
                    f"instΔ={rows[-1]['inst_reduction_pct']:.1f}%"
                )
                if i >= AI_TIER_LO and spd_det:
                    msg += f", det-MAC/XSC={spd_det:.2f}×"
                msg += f" ({pair_dt:.1f}s)"
                log(msg)

    out_csv = RESULTS_DIR / "benchmark_matrix.csv"
    if rows:
        with open(out_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        log(f"Wrote {out_csv}")


if __name__ == "__main__":
    main()
