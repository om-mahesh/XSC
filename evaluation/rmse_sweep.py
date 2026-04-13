#!/usr/bin/env python3
"""
EVALUATION 1 — RMSE sweep across bitstream lengths (naive LFSR, XSC-managed, Sobol).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
if str(_SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT.parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats.qmc import Sobol

from xsc_rtl_model import LFSR16, SCCMonitorFullRange, THRESHOLD_Q1_14_DEFAULT

COEFFS = np.array([8, 16, 32, 64, 96, 128, 160, 192, 192, 160, 128, 96, 64, 32, 16, 8], dtype=np.float64)
INPUTS = np.array(
    [100, 150, 200, 180, 160, 140, 120, 100, 80, 60, 40, 60, 80, 100, 120, 140],
    dtype=np.float64,
)
C_U = COEFFS / 255.0
X_U = INPUTS / 255.0
EXACT_DOT = float(np.dot(C_U, X_U))


def run_fir_trial_mode_a(n: int, trial_seed: int) -> float:
    acc = 0.0
    for i in range(16):
        seed_c = (trial_seed * 1315423911 + i * 2654435761 + int(C_U[i] * 255)) & 0xFFFF or 1
        seed_x = (trial_seed * 2246822519 + i * 3266489917 + int(X_U[i] * 255)) & 0xFFFF or 1
        lc = LFSR16(seed_c)
        lx = LFSR16(seed_x)
        perm = 0
        pop = 0
        for _ in range(n):
            bc = lc.permuted_bit(perm)
            bx = lx.permuted_bit(perm)
            pop += bc * bx
            lc.step()
            lx.step()
        acc += pop / float(n)
    return acc


def run_fir_trial_mode_b(n: int, trial_seed: int, threshold: int = THRESHOLD_Q1_14_DEFAULT) -> float:
    acc = 0.0
    scc = SCCMonitorFullRange(threshold=threshold)
    for i in range(16):
        scc.reset()
        seed_c = (trial_seed * 1315423911 + i * 2654435761 + int(C_U[i] * 255)) & 0xFFFF or 1
        seed_x = (trial_seed * 2246822519 + i * 3266489917 + int(X_U[i] * 255)) & 0xFFFF or 1
        lc = LFSR16(seed_c)
        lx = LFSR16(seed_x)
        perm_c = 0
        perm_x = i % 8
        pop = 0
        for _ in range(n):
            bc = lc.permuted_bit(perm_c)
            bx = lx.permuted_bit(perm_x)
            _, hc = scc.step(bc, bx, True)
            pop += bc * bx
            lc.step()
            lx.step()
            if hc:
                perm_c = (perm_c + 1) & 7
                perm_x = (perm_x + 1) & 7
        acc += pop / float(n)
    return acc


def run_fir_trial_mode_c(n: int, trial_seed: int) -> float:
    rng = np.random.default_rng(trial_seed)
    acc = 0.0
    for i in range(16):
        sob = Sobol(d=2, scramble=True, seed=int(rng.integers(1, 2**31)))
        u = sob.random(n)
        bc = u[:, 0] < C_U[i]
        bx = u[:, 1] < X_U[i]
        acc += float(np.dot(bc.astype(np.float64), bx.astype(np.float64)) / n)
    return acc


def rmse_for_n_packed(args: tuple[int, int, int, int]) -> tuple[int, float, float, float]:
    """Worker: (n, trials, base_seed, chunk_id) — returns (n, rmse_a, rmse_b, rmse_c)."""
    n, trials, base_seed, _ = args
    rng = np.random.default_rng(base_seed)
    err_a = np.empty(trials)
    err_b = np.empty(trials)
    err_c = np.empty(trials)
    for t in range(trials):
        ts = int(rng.integers(0, 2**31 - 1))
        ea = run_fir_trial_mode_a(n, ts)
        eb = run_fir_trial_mode_b(n, ts)
        ec = run_fir_trial_mode_c(n, ts)
        err_a[t] = ea - EXACT_DOT
        err_b[t] = eb - EXACT_DOT
        err_c[t] = ec - EXACT_DOT
    return (
        n,
        float(np.sqrt(np.mean(err_a**2))),
        float(np.sqrt(np.mean(err_b**2))),
        float(np.sqrt(np.mean(err_c**2))),
    )


def main() -> None:
    import json

    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=10_000)
    ap.add_argument(
        "--max-n",
        type=int,
        default=1024,
        help="Upper cap on N (default 1024 = full sweep [16..1024]).",
    )
    ap.add_argument("--base-seed", type=int, default=42)
    args = ap.parse_args()

    all_ns = np.array([16, 32, 64, 128, 256, 512, 1024], dtype=int)
    ns = all_ns[all_ns <= args.max_n]
    print("RMSE sweep — exact FIR (unit-interval): {:.8f}".format(EXACT_DOT), flush=True)
    print(
        f"Trials per N: {args.trials} (sequential per N; inner work scales as N * trials * 16 taps).",
        flush=True,
    )
    hdr = f"{'N':>5} {'RMSE_A':>12} {'RMSE_B':>12} {'RMSE_C':>12}"
    print(hdr, flush=True)
    print("-" * len(hdr), flush=True)

    jobs = [(int(n), args.trials, args.base_seed + int(n), i) for i, n in enumerate(ns)]
    results_map: dict[int, tuple[float, float, float]] = {}
    for j in jobs:
        n = j[0]
        print(f"  … running N={n} (this can take several minutes for large N) …", flush=True)
        n, ra, rb, rc = rmse_for_n_packed(j)
        results_map[n] = (ra, rb, rc)
        print(f"  … done N={n}", flush=True)

    ra_list, rb_list, rc_list = [], [], []
    idx256_reduction = float("nan")
    for n in ns:
        ra, rb, rc = results_map[int(n)]
        ra_list.append(ra)
        rb_list.append(rb)
        rc_list.append(rc)
        print(f"{n:5d} {ra:12.6f} {rb:12.6f} {rc:12.6f}", flush=True)
        if int(n) == 256:
            idx256_reduction = 100.0 * (1.0 - rb / ra)

    if not np.isnan(idx256_reduction):
        print(f"\nAt N=256: RMSE reduction (B vs A): {idx256_reduction:.4f}%")
    else:
        print("\n(N=256 not in sweep — no B-vs-A reduction at 256 printed.)")

    fig, ax = plt.subplots(figsize=(6.4, 4.5))
    ax.loglog(ns, ra_list, "o-", label="A: naive LFSR (perm 0)")
    ax.loglog(ns, rb_list, "s-", label="B: XSC-managed (SCC perm switch)")
    ax.loglog(ns, rc_list, "^-", label="C: Sobol QMC")
    ax.set_xlabel("Bitstream length N (per tap)")
    ax.set_ylabel("RMSE vs exact FP dot product")
    ax.grid(True, which="both", ls=":", alpha=0.6)
    ax.legend()
    fig.tight_layout()
    pdf = _SCRIPT.parent / "fig1_rmse_sweep.pdf"
    fig.savefig(pdf, format="pdf")
    plt.close()
    print(f"\nSaved {pdf}")

    outd = _SCRIPT.parent / "out"
    outd.mkdir(exist_ok=True)
    with open(outd / "eval1_rmse.json", "w") as f:
        json.dump(
            {
                "trials_per_n": args.trials,
                "N": [int(x) for x in ns],
                "rmse_naive": ra_list,
                "rmse_xsc": rb_list,
                "rmse_sobol": rc_list,
                "rmse_reduction_pct_B_vs_A_at_256": idx256_reduction,
            },
            f,
            indent=2,
        )


if __name__ == "__main__":
    main()
