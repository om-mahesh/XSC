#!/usr/bin/env python3
"""
Layer-wise and task-level accuracy for a tiny unipolar SC MLP (8 -> 8 -> 4).

Each MAC is an 8-term unipolar stochastic dot with the same bit-exact SCC policy
as rmse_sweep.py (mode A: fixed perm-0; mode B: SCC-feedback perm bumps).

Metrics (Monte Carlo over random inputs, fixed weights):
  - RMSE / MAE of hidden activations vs FP reference (layer 1)
  - RMSE / MAE of logits vs FP reference (layer 2, compounding SC error)
  - Top-1 agreement: fraction of trials where argmax(SC logits) == argmax(FP logits)

Also scans stream length N to expose accuracy vs bit-budget (performance-accuracy
tradeoff under adaptive control).

Outputs:
  evaluation/out/eval_mlp_layers.json
  evaluation/fig_mlp_tradeoff.pdf (optional)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
if str(_SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT.parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from xsc_rtl_model import LFSR16, SCCMonitorFullRange, THRESHOLD_Q1_14_DEFAULT


def _u8(v: float) -> int:
    return int(np.clip(round(float(v) * 255.0), 1, 254))


def _sc_dot8(
    c: np.ndarray,
    x: np.ndarray,
    n_bits: int,
    trial_seed: int,
    row_tag: int,
    *,
    adaptive: bool,
    threshold: int = THRESHOLD_Q1_14_DEFAULT,
) -> float:
    """Unnormalized sum_i c_i * x_i; c,x length 8 in [0,1]."""
    acc = 0.0
    thr = threshold
    for i in range(8):
        seed_c = (
            trial_seed * 1315423911 + row_tag * 9973 + i * 2654435761 + _u8(c[i]) * 17
        ) & 0xFFFF or 1
        seed_x = (
            trial_seed * 2246822519 + row_tag * 10009 + i * 3266489917 + _u8(x[i]) * 31
        ) & 0xFFFF or 1
        lc = LFSR16(seed_c)
        lx = LFSR16(seed_x)
        perm_c = 0
        perm_x = i % 8
        scc = SCCMonitorFullRange(threshold=thr) if adaptive else None
        pop = 0
        for _ in range(n_bits):
            if adaptive:
                bc = lc.permuted_bit(perm_c)
                bx = lx.permuted_bit(perm_x)
                _, hc = scc.step(bc, bx, True)  # type: ignore[union-attr]
                pop += bc * bx
                lc.step()
                lx.step()
                if hc:
                    perm_c = (perm_c + 1) & 7
                    perm_x = (perm_x + 1) & 7
            else:
                perm = 0
                bc = lc.permuted_bit(perm)
                bx = lx.permuted_bit(perm)
                pop += bc * bx
                lc.step()
                lx.step()
        acc += pop / float(n_bits)
    return float(acc)


def fp_forward(x: np.ndarray, W1: np.ndarray, W2: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    h = W1 @ x
    y = W2 @ h
    return h, y


def sc_forward(
    x: np.ndarray,
    W1: np.ndarray,
    W2: np.ndarray,
    n_bits: int,
    trial_seed: int,
    *,
    adaptive: bool,
) -> tuple[np.ndarray, np.ndarray]:
    h = np.empty(8, dtype=np.float64)
    for j in range(8):
        h[j] = _sc_dot8(W1[j], x, n_bits, trial_seed, row_tag=j, adaptive=adaptive)
    y = np.empty(4, dtype=np.float64)
    for k in range(4):
        y[k] = _sc_dot8(W2[k], h, n_bits, trial_seed, row_tag=64 + k, adaptive=adaptive)
    return h, y


def run_study(
    *,
    trials: int,
    base_seed: int,
    n_bits: int,
    W1: np.ndarray,
    W2: np.ndarray,
) -> dict:
    rng = np.random.default_rng(base_seed)
    e1_fixed = []
    e1_adap = []
    e2_fixed = []
    e2_adap = []
    ok_fixed = []
    ok_adap = []
    m1f, m1a, m2f, m2a = [], [], [], []

    for _t in range(trials):
        ts = int(rng.integers(0, 2**31 - 1))
        x = rng.uniform(0.12, 0.88, size=8)
        h_fp, y_fp = fp_forward(x, W1, W2)
        lab = int(np.argmax(y_fp))

        h_fx, y_fx = sc_forward(x, W1, W2, n_bits, ts, adaptive=False)
        h_ax, y_ax = sc_forward(x, W1, W2, n_bits, ts, adaptive=True)

        e1_fixed.append(float(np.linalg.norm(h_fp - h_fx) / np.sqrt(8.0)))
        e1_adap.append(float(np.linalg.norm(h_fp - h_ax) / np.sqrt(8.0)))
        e2_fixed.append(float(np.linalg.norm(y_fp - y_fx) / np.sqrt(4.0)))
        e2_adap.append(float(np.linalg.norm(y_fp - y_ax) / np.sqrt(4.0)))
        ok_fixed.append(int(np.argmax(y_fx) == lab))
        ok_adap.append(int(np.argmax(y_ax) == lab))
        m1f.append(float(np.mean(np.abs(h_fp - h_fx))))
        m1a.append(float(np.mean(np.abs(h_fp - h_ax))))
        m2f.append(float(np.mean(np.abs(y_fp - y_fx))))
        m2a.append(float(np.mean(np.abs(y_fp - y_ax))))

    out = {
        "n_bits": n_bits,
        "trials": trials,
        "threshold_q14": int(THRESHOLD_Q1_14_DEFAULT),
        "layer1_hidden_rmse_rmsdim": {
            "fixed_perm0": float(np.mean(e1_fixed)),
            "scc_feedback": float(np.mean(e1_adap)),
        },
        "layer1_mae_per_unit": {
            "fixed_perm0": float(np.mean(m1f)),
            "scc_feedback": float(np.mean(m1a)),
        },
        "layer2_logits_rmse_rmsdim": {
            "fixed_perm0": float(np.mean(e2_fixed)),
            "scc_feedback": float(np.mean(e2_adap)),
        },
        "layer2_mae_per_unit": {
            "fixed_perm0": float(np.mean(m2f)),
            "scc_feedback": float(np.mean(m2a)),
        },
        "top1_match_rate_argmax_logits": {
            "fixed_perm0": float(np.mean(ok_fixed)),
            "scc_feedback": float(np.mean(ok_adap)),
        },
    }
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trials", type=int, default=1200)
    ap.add_argument("--base-seed", type=int, default=42)
    ap.add_argument("--scan-n", action="store_true", help="Scan N in {32,64,128,256} for tradeoff plot/table")
    args = ap.parse_args()

    rng_w = np.random.default_rng(4242)
    W1 = rng_w.uniform(0.18, 0.82, (8, 8))
    W2 = rng_w.uniform(0.18, 0.82, (4, 8))

    outd = _SCRIPT.parent / "out"
    outd.mkdir(exist_ok=True)

    if args.scan_n:
        n_list = [32, 64, 128, 256]
        scan = {}
        for n in n_list:
            scan[str(n)] = run_study(trials=min(args.trials, 800), base_seed=args.base_seed + n, n_bits=n, W1=W1, W2=W2)
        payload = {
            "weights_note": "Fixed W1(8x8), W2(4x8) drawn once (seed 4242); inputs uniform per trial.",
            "tradeoff_scan": scan,
        }
        (outd / "eval_mlp_layers.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        # Plot top-1
        fig, ax = plt.subplots(figsize=(4.2, 2.8))
        ns = n_list
        yf = [scan[str(n)]["top1_match_rate_argmax_logits"]["fixed_perm0"] for n in ns]
        ya = [scan[str(n)]["top1_match_rate_argmax_logits"]["scc_feedback"] for n in ns]
        ax.plot(ns, yf, "o-", label="Fixed perm-0", lw=1.0, ms=4)
        ax.plot(ns, ya, "s-", label="SCC-feedback", lw=1.0, ms=4)
        ax.set_xlabel("$N$ bits / MAC")
        ax.set_ylabel("Top-1 agreement w/ FP")
        ax.set_ylim(0.0, 1.02)
        ax.grid(True, ls=":", alpha=0.6)
        ax.legend(fontsize=8)
        fig.tight_layout()
        p = _SCRIPT.parent / "fig_mlp_tradeoff.pdf"
        fig.savefig(p, format="pdf")
        plt.close()
        print(f"Wrote {outd / 'eval_mlp_layers.json'} and {p}", flush=True)
    else:
        n_main = 128
        payload = {
            "weights_note": "Fixed W1(8x8), W2(4x8) drawn once (seed 4242).",
            "primary_n128": run_study(
                trials=args.trials, base_seed=args.base_seed, n_bits=n_main, W1=W1, W2=W2
            ),
        }
        (outd / "eval_mlp_layers.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Wrote {outd / 'eval_mlp_layers.json'}", flush=True)


if __name__ == "__main__":
    main()
