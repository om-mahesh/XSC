#!/usr/bin/env python3
"""EVALUATION 3 — Full-range SCC estimator vs population Pearson (proves P≈0.5 fix)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
if str(_SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT.parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from xsc_rtl_model import approximate_scc_p_half_q14, scc_estimate_combinational

MASK64 = (1 << 64) - 1

# Monte Carlo draws per (p_a, p_b, rho); max error can only increase with more draws.
TRIALS_PER_COMBO = 2048


def clamped_p11(p_a: float, p_b: float, rho: float) -> tuple[float, float]:
    va = p_a * (1.0 - p_a)
    vb = p_b * (1.0 - p_b)
    if va <= 0.0 or vb <= 0.0:
        return p_a * p_b, 0.0
    cov = float(rho) * math.sqrt(va * vb)
    p11 = p_a * p_b + cov
    lo = max(0.0, p_a + p_b - 1.0)
    hi = min(p_a, p_b)
    p11c = min(hi, max(lo, p11))
    true_scc = (p11c - p_a * p_b) / math.sqrt(va * vb)
    return p11c, float(true_scc)


def window_from_iid_pairs(
    rng: np.random.Generator, p_a: float, p_b: float, p11: float, n: int = 64
) -> tuple[int, int]:
    p10 = p_a - p11
    p01 = p_b - p11
    p00 = 1.0 - p_a - p_b + p11
    probs = np.array([p00, p01, p10, p11], dtype=np.float64)
    probs = np.maximum(probs, 0.0)
    probs /= probs.sum()
    idx = rng.choice(4, size=n, p=probs)
    lut_a = np.array([0, 0, 1, 1], dtype=np.uint8)
    lut_b = np.array([0, 1, 0, 1], dtype=np.uint8)
    abits = lut_a[idx]
    bbits = lut_b[idx]
    wa = wb = 0
    for i in range(n):
        wa = ((wa << 1) | int(abits[i])) & MASK64
        wb = ((wb << 1) | int(bbits[i])) & MASK64
    return wa, wb


def legacy_est_scale(cnt_a: int, cnt_b: int, cnt_ab: int) -> float:
    q = approximate_scc_p_half_q14(cnt_ab, cnt_a, cnt_b)
    return float(q) / 128.0


def main() -> None:
    grid = [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]
    rhos = [0.0, 0.3, 0.6, 0.9]
    rng = np.random.default_rng(2026)

    max_err_full = np.zeros((len(grid), len(grid)), dtype=np.float64)
    glob_max_full = 0.0
    glob_max_legacy = 0.0

    for ia, p_a in enumerate(grid):
        for ib, p_b in enumerate(grid):
            cell_max_full = 0.0
            for rho in rhos:
                p11, true_scc = clamped_p11(p_a, p_b, rho)
                for _ in range(TRIALS_PER_COMBO):
                    wa, wb = window_from_iid_pairs(rng, p_a, p_b, p11, 64)
                    est_q = scc_estimate_combinational(wa, wb)
                    ef = abs(est_q / 16384.0 - true_scc)
                    cell_max_full = max(cell_max_full, ef)
                    glob_max_full = max(glob_max_full, ef)

                    ca = int(wa).bit_count()
                    cb = int(wb).bit_count()
                    cab = int(wa & wb).bit_count()
                    el = abs(legacy_est_scale(cab, ca, cb) - true_scc)
                    glob_max_legacy = max(glob_max_legacy, el)

            max_err_full[ia, ib] = cell_max_full

    print(
        f"Max |Q1.14 estimate − population ρ| over all (p_a, p_b, ρ) and "
        f"{TRIALS_PER_COMBO} stochastic windows per combo: {glob_max_full:.8f}"
    )
    print(
        f"Max legacy P≈0.5 lane |error| on identical draws (global max): {glob_max_legacy:.8f}"
    )

    fig, ax = plt.subplots(figsize=(5.5, 5))
    im = ax.imshow(
        max_err_full.T,
        origin="lower",
        extent=[grid[0], grid[-1], grid[0], grid[-1]],
        aspect="auto",
        cmap="magma",
    )
    ax.set_xlabel("p_a")
    ax.set_ylabel("p_b")
    ax.set_title(
        "Max |SCC_est − ρ_true| (full-range, Q1.14)\n"
        f"max over ρ∈{{0,0.3,0.6,0.9}}, {TRIALS_PER_COMBO} windows / (p_a,p_b,ρ)"
    )
    fig.colorbar(im, ax=ax, label="max abs error")
    fig.tight_layout()
    pdf = _SCRIPT.parent / "fig_estimator_heatmap.pdf"
    fig.savefig(pdf, format="pdf")
    plt.close()
    print(f"Saved {pdf}")

    outd = _SCRIPT.parent / "out"
    outd.mkdir(exist_ok=True)
    with open(outd / "eval3_estimator.json", "w") as f:
        json.dump(
            {
                "max_abs_error_full_range": glob_max_full,
                "max_abs_error_legacy_p_half_global": glob_max_legacy,
                "trials_per_pa_p_b_rho": TRIALS_PER_COMBO,
                "grid": grid,
                "rhos": rhos,
                "error_metric": "max_abs_vs_population_rho_monte_carlo",
                "max_abs_error_grid_11x11": max_err_full.tolist(),
            },
            f,
            indent=2,
        )


if __name__ == "__main__":
    main()
