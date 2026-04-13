#!/usr/bin/env python3
"""EVALUATION 6 — Adversarial stress: random 3×3×8 weight tensors (default 1000)."""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

_SCRIPT = Path(__file__).resolve()
if str(_SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT.parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from xsc_rtl_model import LFSR16, SCCMonitorFullRange, THRESHOLD_Q1_14_DEFAULT, scgen_word

KH, KW, CH, CHUNKS = 3, 3, 8, 1
INPUT = np.array(
    [
        [[100, 150, 120, 200, 80, 160, 140, 100], [120, 180, 140, 220, 100, 180, 160, 120], [110, 160, 130, 210, 90, 170, 150, 110]],
        [[130, 190, 150, 230, 110, 190, 170, 130], [200, 240, 180, 250, 150, 220, 200, 180], [140, 200, 160, 240, 120, 200, 180, 140]],
        [[90, 140, 110, 190, 70, 150, 130, 90], [100, 150, 120, 200, 80, 160, 140, 100], [95, 145, 115, 195, 75, 155, 135, 95]],
    ],
    dtype=np.float64,
)
INPUT_U = INPUT / 255.0


def conv_exact(weights_u: np.ndarray) -> float:
    return float(np.sum(weights_u * INPUT_U))


def conv_naive_lfsr(w8: np.ndarray) -> float:
    """All permutations 0 (adversarial correlation)."""
    acc = 0.0
    for kh in range(KH):
        for kw in range(KW):
            for ch in range(CH):
                w = int(w8[kh, kw, ch])
                x = int(INPUT[kh, kw, ch])
                cell = 0.0
                for c in range(CHUNKS):
                    sw = scgen_word(LFSR16((w + c * 0x100) & 0xFFFF or 1), 0)
                    sx = scgen_word(LFSR16((x + c * 0x100) & 0xFFFF or 1), 0)
                    cell += bin(int(sw) & int(sx)).count("1") / 32.0
                acc += cell / CHUNKS
    return acc


def conv_xsc_managed(w8: np.ndarray, threshold: int = THRESHOLD_Q1_14_DEFAULT) -> float:
    """SCC-driven permutation: bump applies before the *next* SCGEN (post-SCDOT), not mid-stream."""
    scc = SCCMonitorFullRange(threshold=threshold)
    perm_c = 0
    bump_next = False
    acc = 0.0
    for kh in range(KH):
        for kw in range(KW):
            for ch in range(CH):
                w = int(w8[kh, kw, ch])
                x = int(INPUT[kh, kw, ch])
                cell = 0.0
                for c in range(CHUNKS):
                    if bump_next:
                        perm_c = (perm_c + 1) & 7
                        bump_next = False
                    pc = perm_c
                    px = (ch + 4) & 7
                    sw = scgen_word(LFSR16((w + c * 0x100) & 0xFFFF or 1), pc)
                    sx = scgen_word(LFSR16((x + c * 0x100) & 0xFFFF or 1), px)
                    last_hc = 0
                    for bi in range(32):
                        ba = (sw >> bi) & 1
                        bb = (sx >> bi) & 1
                        _, last_hc = scc.step(ba, bb, True)
                    bump_next = bool(last_hc)
                    cell += bin(int(sw) & int(sx)).count("1") / 32.0
                acc += cell / CHUNKS
    return acc


def _stress_worker(seed: int) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    w8 = rng.integers(0, 256, size=(KH, KW, CH), dtype=np.int64)
    wu = w8.astype(np.float64) / 255.0
    ex = conv_exact(wu)
    est_n = conv_naive_lfsr(w8.astype(np.uint8))
    est_x = conv_xsc_managed(w8.astype(np.uint8))
    return abs(est_n - ex), abs(est_x - ex)


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--tensors", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()

    rng = np.random.default_rng(424242)
    n_tensors = args.tensors
    seeds = rng.integers(0, 2**31 - 1, size=n_tensors, dtype=np.int64)
    err_n = np.empty(n_tensors)
    err_x = np.empty(n_tensors)
    workers = max(1, args.workers)
    if workers == 1:
        for i in range(n_tensors):
            err_n[i], err_x[i] = _stress_worker(int(seeds[i]))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_stress_worker, int(seeds[i])): i for i in range(n_tensors)}
            for fut in as_completed(futs):
                i = futs[fut]
                a, b = fut.result()
                err_n[i] = a
                err_x[i] = b

    def stats_arr(a: np.ndarray) -> dict:
        return {
            "mean": float(np.mean(a)),
            "p95": float(np.quantile(a, 0.95)),
            "worst": float(np.max(a)),
        }

    sn = stats_arr(err_n)
    sx = stats_arr(err_x)
    print(f"Per-layer |error| (vs FP MAC), n={n_tensors} random weight tensors, CHUNKS={CHUNKS}")
    print(f"  Naive LFSR:  mean={sn['mean']:.6f}  p95={sn['p95']:.6f}  worst={sn['worst']:.6f}")
    print(f"  XSC-managed: mean={sx['mean']:.6f}  p95={sx['p95']:.6f}  worst={sx['worst']:.6f}")

    n = err_n.size
    yn = np.arange(1, n + 1, dtype=np.float64) / n
    xn = np.sort(err_n)
    xa = np.sort(err_x)
    fig, ax = plt.subplots(figsize=(5, 4))
    ax.plot(xn, yn, label="Naive LFSR")
    ax.plot(xa, yn, label="XSC-managed")
    ax.set_xlabel("Absolute error")
    ax.set_ylabel("CDF")
    ax.set_title("Stress test — conv MAC error CDF")
    ax.grid(True, ls=":", alpha=0.5)
    ax.legend()
    fig.tight_layout()
    pdf = _SCRIPT.parent / "fig_stress_cdf.pdf"
    fig.savefig(pdf, format="pdf")
    plt.close()
    print(f"Saved {pdf}")

    outd = _SCRIPT.parent / "out"
    outd.mkdir(exist_ok=True)
    with open(outd / "eval6_stress.json", "w") as f:
        json.dump(
            {"naive": sn, "xsc": sx, "tensors": n_tensors, "chunks_per_mac": CHUNKS},
            f,
            indent=2,
        )


if __name__ == "__main__":
    main()
