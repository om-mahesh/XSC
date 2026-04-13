#!/usr/bin/env python3
"""
Generate a proper 3-panel fig_mlp_tradeoff.pdf:
  Panel 1 (top):    Layer-1 MAE vs N
  Panel 2 (middle): Layer-2 MAE vs N
  Panel 3 (bottom): Top-1 agreement vs N
Overwrites evaluation/fig_mlp_tradeoff.pdf
"""
from __future__ import annotations

import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from xsc_rtl_model import LFSR16, SCCMonitorFullRange, THRESHOLD_Q1_14_DEFAULT


def _u8(v: float) -> int:
    return int(np.clip(round(float(v) * 255.0), 1, 254))


def _sc_dot8(c, x, n_bits, trial_seed, row_tag, *, adaptive, threshold=THRESHOLD_Q1_14_DEFAULT):
    acc = 0.0
    for i in range(8):
        seed_c = (trial_seed * 1315423911 + row_tag * 9973 + i * 2654435761 + _u8(c[i]) * 17) & 0xFFFF or 1
        seed_x = (trial_seed * 2246822519 + row_tag * 10009 + i * 3266489917 + _u8(x[i]) * 31) & 0xFFFF or 1
        lc = LFSR16(seed_c)
        lx = LFSR16(seed_x)
        perm_c = 0
        perm_x = i % 8
        scc = SCCMonitorFullRange(threshold=threshold) if adaptive else None
        pop = 0
        for _ in range(n_bits):
            if adaptive:
                bc = lc.permuted_bit(perm_c)
                bx = lx.permuted_bit(perm_x)
                _, hc = scc.step(bc, bx, True)
                pop += bc * bx
                lc.step(); lx.step()
                if hc:
                    perm_c = (perm_c + 1) & 7
                    perm_x = (perm_x + 1) & 7
            else:
                bc = lc.permuted_bit(0)
                bx = lx.permuted_bit(0)
                pop += bc * bx
                lc.step(); lx.step()
        acc += pop / float(n_bits)
    return float(acc)


def fp_forward(x, W1, W2):
    return W1 @ x, W2 @ (W1 @ x)


def sc_forward(x, W1, W2, n_bits, trial_seed, *, adaptive):
    h = np.array([_sc_dot8(W1[j], x, n_bits, trial_seed, j, adaptive=adaptive) for j in range(8)])
    y = np.array([_sc_dot8(W2[k], h, n_bits, trial_seed, 64 + k, adaptive=adaptive) for k in range(4)])
    return h, y


def run_n(n_bits, trials, base_seed, W1, W2):
    rng = np.random.default_rng(base_seed + n_bits)
    m1f, m1a, m2f, m2a, ok_f, ok_a = [], [], [], [], [], []
    for _ in range(trials):
        ts = int(rng.integers(0, 2**31 - 1))
        x = rng.uniform(0.12, 0.88, 8)
        h_fp, y_fp = fp_forward(x, W1, W2)
        lab = int(np.argmax(y_fp))
        h_fx, y_fx = sc_forward(x, W1, W2, n_bits, ts, adaptive=False)
        h_ax, y_ax = sc_forward(x, W1, W2, n_bits, ts, adaptive=True)
        m1f.append(float(np.mean(np.abs(h_fp - h_fx))))
        m1a.append(float(np.mean(np.abs(h_fp - h_ax))))
        m2f.append(float(np.mean(np.abs(y_fp - y_fx))))
        m2a.append(float(np.mean(np.abs(y_fp - y_ax))))
        ok_f.append(int(np.argmax(y_fx) == lab))
        ok_a.append(int(np.argmax(y_ax) == lab))
    return (float(np.mean(m1f)), float(np.mean(m1a)),
            float(np.mean(m2f)), float(np.mean(m2a)),
            float(np.mean(ok_f)), float(np.mean(ok_a)))


def main() -> None:
    rng_w = np.random.default_rng(4242)
    W1 = rng_w.uniform(0.18, 0.82, (8, 8))
    W2 = rng_w.uniform(0.18, 0.82, (4, 8))

    n_list = [32, 64, 128, 256]
    trials = 600
    base_seed = 42

    results = [run_n(n, trials, base_seed, W1, W2) for n in n_list]
    m1f = [r[0] for r in results]
    m1a = [r[1] for r in results]
    m2f = [r[2] for r in results]
    m2a = [r[3] for r in results]
    ok_f = [r[4] for r in results]
    ok_a = [r[5] for r in results]

    # Horizontal 3-panel layout — compact vertical footprint
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.2), sharey=False)

    kw_fixed = dict(marker="o", lw=1.2, ms=3.5, color="#1f77b4", label="Fixed perm-0")
    kw_adap  = dict(marker="s", lw=1.2, ms=3.5, color="#d62728", label="SCC-feedback")

    # Panel (a): Layer-1 MAE
    axes[0].plot(n_list, m1f, **kw_fixed)
    axes[0].plot(n_list, m1a, **kw_adap)
    axes[0].set_ylabel("MAE / unit", fontsize=7)
    axes[0].set_xlabel("$N$ bits/MAC", fontsize=7)
    axes[0].set_title("(a) Layer-1 MAE", fontsize=7)
    axes[0].grid(True, ls=":", alpha=0.5)
    axes[0].legend(fontsize=6, loc="upper right")
    axes[0].tick_params(labelsize=6)

    # Panel (b): Layer-2 MAE
    axes[1].plot(n_list, m2f, **kw_fixed)
    axes[1].plot(n_list, m2a, **kw_adap)
    axes[1].set_xlabel("$N$ bits/MAC", fontsize=7)
    axes[1].set_title("(b) Layer-2 MAE", fontsize=7)
    axes[1].grid(True, ls=":", alpha=0.5)
    axes[1].tick_params(labelsize=6)

    # Panel (c): Top-1 agreement
    axes[2].plot(n_list, ok_f, **kw_fixed)
    axes[2].plot(n_list, ok_a, **kw_adap)
    axes[2].set_ylabel("Top-1 agreement", fontsize=7)
    axes[2].set_xlabel("$N$ bits/MAC", fontsize=7)
    axes[2].set_title("(c) Top-1 agreement", fontsize=7)
    axes[2].set_ylim(0.0, 1.02)
    axes[2].grid(True, ls=":", alpha=0.5)
    axes[2].tick_params(labelsize=6)

    fig.tight_layout(w_pad=1.2)

    out = _DIR / "fig_mlp_tradeoff.pdf"
    fig.savefig(out, format="pdf", bbox_inches="tight")
    plt.close()
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
