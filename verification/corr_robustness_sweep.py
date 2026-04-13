#!/usr/bin/env python3
"""
corr_robustness_sweep.py — Correlation-study grid for XSC (paper Sec.~D).

Sweeps (defaults match manuscript):
  - Stream length N ∈ {64, 128, 256, 512, 1024} bit-pairs
  - SCC decision threshold θ ∈ {0.05, 0.10, 0.15, 0.20} (maps to RTL-style int scale)
  - Seeds: shared LFSR path vs independent seeds
  - Permutation policy: same index vs rotated (split) indices
  - Marginal distributions: uniform, clustered, sparse, near_0.5

Uses SCCMonitorSimulator from xsc_verify.py for bit-accurate monitor dynamics
relative to the verification model. Also records empirical Pearson SCC on sampled bits.

Usage:
  python3 corr_robustness_sweep.py -o ../gem5/results/corr_robustness.csv
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "verification"))
from xsc_verify import SCCMonitorSimulator  # noqa: E402


def theta_to_threshold_q14(theta: float) -> int:
    """Match xsc_verify SCCMonitorSimulator threshold scale (~1638 ≈ 0.1)."""
    v = int(round(theta * 16384.0))
    return max(256, min(v, 12000))


def sample_marginal_p(rng: np.random.Generator, dist: str) -> float:
    if dist == "uniform":
        return float(rng.uniform(0.10, 0.90))
    if dist == "clustered":
        return float(rng.choice([0.15, 0.85]))
    if dist == "sparse":
        return 0.05 if rng.random() < 0.88 else 0.85
    if dist == "near_0.5":
        return float(rng.uniform(0.45, 0.55))
    raise ValueError(dist)


def gen_bit_pair(
    rng: np.random.Generator,
    dist: str,
    shared: bool,
    perm_mode: str,
    t: int,
    lfsr_state: list[int],
) -> tuple[int, int]:
    """Return one bit from stream A and one from stream B."""
    if shared:
        s = lfsr_state[0]
        if perm_mode == "same_perm":
            bit_a = (s >> (t % 16)) & 1
            bit_b = (s >> ((t + 1) % 16)) & 1
        else:
            bit_a = (s >> (t % 16)) & 1
            bit_b = (s >> ((t + 7) % 16)) ^ ((s >> ((t + 3) % 16)) & 1)
        fb = s & 1
        s = (s >> 1) ^ (0xB400 if fb else 0)
        s &= 0xFFFF
        if s == 0:
            s = 1
        lfsr_state[0] = s
        return bit_a, bit_b

    pa = sample_marginal_p(rng, dist)
    pb = sample_marginal_p(rng, dist)
    if perm_mode == "same_perm":
        pb = pa + (pb - pa) * 0.15  # mild coupling
    bit_a = 1 if rng.random() < pa else 0
    bit_b = 1 if rng.random() < pb else 0
    return bit_a, bit_b


def empirical_scc(bits_a: np.ndarray, bits_b: np.ndarray) -> float:
    a = bits_a.astype(np.float64)
    b = bits_b.astype(np.float64)
    pa = float(a.mean())
    pb = float(b.mean())
    pab = float((a * b).mean())
    num = pab - pa * pb
    # Guard degenerate marginals (would inflate Pearson ratio in short windows).
    den = math.sqrt(max(pa * (1.0 - pa) * pb * (1.0 - pb), 1e-12))
    v = num / den
    return float(max(-1.0, min(1.0, v)))


def run_one(
    n_bits: int,
    theta: float,
    shared: bool,
    perm_mode: str,
    dist: str,
    seed: int,
) -> dict:
    rng = np.random.default_rng(seed)
    th = theta_to_threshold_q14(theta)
    mon = SCCMonitorSimulator(threshold=th)
    lfsr = [0xACE1 + seed]
    bits_a = []
    bits_b = []
    highs = 0
    max_abs_emp = 0.0
    for t in range(n_bits):
        ba, bb = gen_bit_pair(rng, dist, shared, perm_mode, t, lfsr)
        bits_a.append(ba)
        bits_b.append(bb)
        mon.feed_samples(ba, bb)
        if mon.high_corr:
            highs += 1
        if t >= 32 and (t & 31) == 0:
            emp = abs(empirical_scc(np.array(bits_a), np.array(bits_b)))
            max_abs_emp = max(max_abs_emp, emp)
    emp_final = abs(empirical_scc(np.array(bits_a), np.array(bits_b)))
    max_abs_emp = max(max_abs_emp, emp_final)
    return {
        "stream_len": n_bits,
        "theta": theta,
        "shared_seeds": int(shared),
        "perm_policy": perm_mode,
        "distribution": dist,
        "high_corr_fraction": highs / max(n_bits, 1),
        "max_abs_empirical_scc": round(max_abs_emp, 6),
        "final_abs_empirical_scc": round(emp_final, 6),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=_ROOT / "gem5" / "results" / "corr_robustness.csv",
    )
    ap.add_argument("--seed-base", type=int, default=0xC0FFEE)
    args = ap.parse_args()

    lengths = [64, 128, 256, 512, 1024]
    thetas = [0.05, 0.10, 0.15, 0.20]
    perms = ["same_perm", "split_perm"]
    dists = ["uniform", "clustered", "sparse", "near_0.5"]
    seed_modes = [False, True]  # independent, shared

    args.output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    run_id = 0
    for n in lengths:
        for theta in thetas:
            for shared in seed_modes:
                for perm_mode in perms:
                    for dist in dists:
                        row = run_one(
                            n,
                            theta,
                            shared,
                            perm_mode,
                            dist,
                            args.seed_base + run_id,
                        )
                        run_id += 1
                        rows.append(row)

    with open(args.output, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} rows to {args.output}")


if __name__ == "__main__":
    main()
