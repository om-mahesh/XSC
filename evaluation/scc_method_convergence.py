#!/usr/bin/env python3
"""
Measure empirical average |SCC| vs stream length for multiple SNG strategies.

Same 16-tap FIR unipolar kernel as rmse_sweep.py. For each trial, tap, and length
N = 2^Nexp, we form length-N operand bitstreams and compute the sample Pearson
correlation on paired bits (equivalently the empirical SCC for Bernoulli marginals).

Outputs
  evaluation/out/eval_scc_methods.json — raw means + metadata
  evaluation/fig_scc_methods_convergence.{pdf,png} — IEEE-width figure

SBoNG: AES S-box nonlinearity after an LFSR byte tap, as in S-box–based SC RNG
articles (e.g. Microprocessors and Microsystems 2018, DOI 10.1016/j.mic.2018.02.008).

Reversed LFSR (1): temporal reversal of the coefficient stream after generation.
Reversed LFSR (2^(N-1)): advance both LFSRs by 2^(Nexp-1) steps before collecting
N bits (phase skip; Nexp is the exponent in 2^Nexp bits).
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
from scipy.stats.qmc import Halton, Sobol

from xsc_rtl_model import LFSR16, SCCMonitorFullRange, THRESHOLD_Q1_14_DEFAULT

# Standard AES SubBytes table (public domain specification).
_AES_SBOX = bytes(
    [
        0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
        0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
        0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
        0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
        0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
        0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
        0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
        0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
        0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
        0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
        0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
        0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
        0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
        0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
        0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
        0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
    ]
)


COEFFS = np.array([8, 16, 32, 64, 96, 128, 160, 192, 192, 160, 128, 96, 64, 32, 16, 8], dtype=np.float64)
INPUTS = np.array(
    [100, 150, 200, 180, 160, 140, 120, 100, 80, 60, 40, 60, 80, 100, 120, 140],
    dtype=np.float64,
)
C_U = COEFFS / 255.0
X_U = INPUTS / 255.0


def _seed_taps(trial_seed: int, tap_i: int) -> tuple[int, int]:
    seed_c = (trial_seed * 1315423911 + tap_i * 2654435761 + int(C_U[tap_i] * 255)) & 0xFFFF or 1
    seed_x = (trial_seed * 2246822519 + tap_i * 3266489917 + int(X_U[tap_i] * 255)) & 0xFFFF or 1
    return seed_c, seed_x


def empirical_abs_scc(bits_a: np.ndarray, bits_b: np.ndarray) -> float:
    a = bits_a.astype(np.float64)
    b = bits_b.astype(np.float64)
    pa = float(a.mean())
    pb = float(b.mean())
    p11 = float((a * b).mean())
    va = pa * (1.0 - pa)
    vb = pb * (1.0 - pb)
    if va <= 1e-15 or vb <= 1e-15:
        return 0.0
    rho = (p11 - pa * pb) / float(np.sqrt(va * vb))
    rho = float(np.clip(rho, -1.0, 1.0))
    return abs(rho)


def collect_lfsr(
    n: int,
    seed_c: int,
    seed_x: int,
    *,
    perm_c: int = 0,
    perm_x: int = 0,
    skip: int = 0,
    reverse_coef: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    lc = LFSR16(seed_c)
    lx = LFSR16(seed_x)
    for _ in range(skip):
        lc.step()
        lx.step()
    bc = np.empty(n, dtype=np.uint8)
    bx = np.empty(n, dtype=np.uint8)
    for k in range(n):
        bc[k] = lc.permuted_bit(perm_c)
        bx[k] = lx.permuted_bit(perm_x)
        lc.step()
        lx.step()
    if reverse_coef:
        bc = bc[::-1].copy()
    return bc, bx


def collect_xsc_managed(n: int, trial_seed: int, tap_i: int, threshold: int) -> tuple[np.ndarray, np.ndarray]:
    scc = SCCMonitorFullRange(threshold=threshold)
    seed_c, seed_x = _seed_taps(trial_seed, tap_i)
    lc = LFSR16(seed_c)
    lx = LFSR16(seed_x)
    perm_c = 0
    perm_x = tap_i % 8
    bc = np.empty(n, dtype=np.uint8)
    bx = np.empty(n, dtype=np.uint8)
    for k in range(n):
        bc[k] = lc.permuted_bit(perm_c)
        bx[k] = lx.permuted_bit(perm_x)
        _, hc = scc.step(int(bc[k]), int(bx[k]), True)
        lc.step()
        lx.step()
        if hc:
            perm_c = (perm_c + 1) & 7
            perm_x = (perm_x + 1) & 7
    return bc, bx


def collect_sobol(n: int, trial_seed: int, tap_i: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(trial_seed ^ (tap_i * 0x9E3779B9))
    sob = Sobol(d=2, scramble=True, seed=int(rng.integers(1, 2**31)))
    u = sob.random(n)
    bc = (u[:, 0] < C_U[tap_i]).astype(np.uint8)
    bx = (u[:, 1] < X_U[tap_i]).astype(np.uint8)
    return bc, bx


def collect_halton(n: int, trial_seed: int, tap_i: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(trial_seed ^ (tap_i * 0x85EBCA6B))
    h = Halton(d=2, scramble=True, seed=int(rng.integers(1, 2**31)))
    u = h.random(n)
    bc = (u[:, 0] < C_U[tap_i]).astype(np.uint8)
    bx = (u[:, 1] < X_U[tap_i]).astype(np.uint8)
    return bc, bx


def collect_sbong(n: int, seed_c: int, seed_x: int, tap_i: int) -> tuple[np.ndarray, np.ndarray]:
    lc = LFSR16(seed_c)
    lx = LFSR16(seed_x)
    th_c = int(np.clip(round(C_U[tap_i] * 255.0), 0, 255))
    th_x = int(np.clip(round(X_U[tap_i] * 255.0), 0, 255))
    bc = np.empty(n, dtype=np.uint8)
    bx = np.empty(n, dtype=np.uint8)
    sbox = _AES_SBOX
    for k in range(n):
        vc = sbox[lc.state & 0xFF]
        vx = sbox[lx.state & 0xFF]
        bc[k] = 1 if vc < th_c else 0
        bx[k] = 1 if vx < th_x else 0
        lc.step()
        lx.step()
    return bc, bx


def collect_fsm_nl(n: int, seed_c: int, seed_x: int, tap_i: int) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic nonlinear 8-bit FSM (distinct recursions) used as structured SNG."""
    a = (seed_c ^ (tap_i * 17)) & 0xFF
    b = (seed_x ^ (tap_i * 37)) & 0xFF
    tc = int(np.clip(round(C_U[tap_i] * 255.0), 0, 255))
    tx = int(np.clip(round(X_U[tap_i] * 255.0), 0, 255))
    bc = np.empty(n, dtype=np.uint8)
    bx = np.empty(n, dtype=np.uint8)
    for k in range(n):
        bc[k] = 1 if a < tc else 0
        bx[k] = 1 if b < tx else 0
        a = ((a << 1) ^ (a >> 5) ^ (a >> 6) ^ 0x3F ^ k) & 0xFF
        b = ((b << 1) ^ (b >> 4) ^ (b >> 7) ^ 0x55 ^ (k * 3)) & 0xFF
    return bc, bx


def trial_mean_abs_scc(
    n: int,
    nexp: int,
    trial_seed: int,
    method: str,
    threshold: int,
) -> float:
    abs_sccs = []
    for tap_i in range(16):
        seed_c, seed_x = _seed_taps(trial_seed, tap_i)
        if method == "sobol":
            bc, bx = collect_sobol(n, trial_seed, tap_i)
        elif method == "halton":
            bc, bx = collect_halton(n, trial_seed, tap_i)
        elif method == "lfsr":
            bc, bx = collect_lfsr(n, seed_c, seed_x, perm_c=0, perm_x=0)
        elif method == "rev_lfsr_1":
            bc, bx = collect_lfsr(n, seed_c, seed_x, perm_c=0, perm_x=0, reverse_coef=True)
        elif method == "rev_lfsr_skip":
            skip = 2 ** (nexp - 1)
            bc, bx = collect_lfsr(n, seed_c, seed_x, perm_c=0, perm_x=0, skip=skip)
        elif method == "fsm":
            bc, bx = collect_fsm_nl(n, seed_c, seed_x, tap_i)
        elif method == "sbong":
            bc, bx = collect_sbong(n, seed_c, seed_x, tap_i)
        elif method == "xsc_managed":
            bc, bx = collect_xsc_managed(n, trial_seed, tap_i, threshold)
        else:
            raise ValueError(method)
        abs_sccs.append(empirical_abs_scc(bc, bx))
    return float(np.mean(abs_sccs))


def run_study(
    nexps: list[int],
    trials: int,
    base_seed: int,
    threshold: int,
) -> dict:
    rng = np.random.default_rng(base_seed)
    methods = [
        "sobol",
        "halton",
        "lfsr",
        "rev_lfsr_1",
        "rev_lfsr_skip",
        "fsm",
        "sbong",
        "xsc_managed",
    ]
    rows = {m: [] for m in methods}
    for nexp in nexps:
        n = 2**nexp
        print(f"N=2^{nexp}={n}, {trials} trials × 16 taps …", flush=True)
        for m in methods:
            acc = 0.0
            for _ in range(trials):
                ts = int(rng.integers(0, 2**31 - 1))
                acc += trial_mean_abs_scc(n, nexp, ts, m, threshold)
            rows[m].append(acc / float(trials))
    return {
        "metric": "mean_abs_empirical_SCC_over_16_taps",
        "trials_per_n": trials,
        "N_exponent": nexps,
        "sequence_length_bits": [2**e for e in nexps],
        "kernel": "16_tap_FIR_unipolar_same_as_rmse_sweep.py",
        "threshold_q14_xsc": int(threshold),
        "methods": rows,
        "references": {
            "SBoNG_model": "LFSR state byte → AES SubBytes → threshold compare to p·255 (S-box SC RNG family, Mic 2018).",
            "so_halton": "scipy.stats.qmc Halton(2) scramble=True (bases 2,3).",
            "so_sobol": "scipy.stats.qmc Sobol(2) scramble=True.",
        },
    }


def plot_figure(data: dict, pdf_path: Path, png_path: Path) -> None:
    nexps = data["N_exponent"]
    x = np.array([2**e for e in nexps], dtype=float)
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"],
            "axes.labelsize": 8.5,
            "axes.titlesize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "legend.fontsize": 5.6,
            "axes.linewidth": 0.55,
            "grid.linewidth": 0.35,
            "lines.solid_capstyle": "round",
        }
    )

    colors = {
        "sobol": "#0b7285",
        "halton": "#5f3dc4",
        "lfsr": "#c92a2a",
        "rev_lfsr_1": "#e67700",
        "rev_lfsr_skip": "#2f9e44",
        "fsm": "#495057",
        "sbong": "#ae3ec9",
        "xsc_managed": "#1864ab",
    }

    def plot_series(
        ax,
        keys_labels_ls_mk_lw: list[tuple[str, str, str | tuple, str, float]],
        markevery: int,
        z_top: str | None,
    ) -> None:
        for key, label, ls, mk, lw in keys_labels_ls_mk_lw:
            y = np.maximum(np.array(data["methods"][key], dtype=float), 1e-12)
            c = colors[key]
            z = 5 if key == z_top else 3
            ax.plot(
                x,
                y,
                linestyle=ls,
                marker=mk,
                color=c,
                label=label,
                lw=lw,
                ms=3.9 if mk != "*" else 5.0,
                markevery=markevery,
                mfc=c,
                mec=c,
                mew=0.3,
                zorder=z,
            )

    npts = len(x)
    markevery = max(1, npts // 3)

    # Landscape (w × h): side-by-side panels so the figure reads as a wide rectangle.
    fig, (ax_qmc, ax_prng) = plt.subplots(
        1,
        2,
        sharex=True,
        sharey=True,
        figsize=(7.15, 2.72),
        gridspec_kw={"wspace": 0.16},
    )
    fig.patch.set_facecolor("white")

    spec_qmc = [
        ("sobol", "Sobol (ref.)", "-", "o", 1.15),
        ("halton", "Halton (2, 3)", (0, (5, 2)), "s", 1.0),
    ]
    spec_prng = [
        ("lfsr", "LFSR", (0, (3, 2)), "^", 0.95),
        ("rev_lfsr_1", "Rev. LFSR (1)", (0, (2, 2)), "v", 0.95),
        ("rev_lfsr_skip", r"Rev. LFSR ($2^{N-1}$)", (0, (1, 1.1)), "D", 0.95),
        ("fsm", "FSM-based", (0, (2.5, 1, 1, 1)), "p", 0.95),
        ("sbong", "SBoNG", ":", "x", 0.95),
        ("xsc_managed", "XSC (this work)", "-", "*", 1.45),
    ]

    plot_series(ax_qmc, spec_qmc, markevery, z_top=None)
    plot_series(ax_prng, spec_prng, markevery, z_top="xsc_managed")

    for ax in (ax_qmc, ax_prng):
        ax.set_xscale("log", base=2)
        ax.set_yscale("log", base=10)
        ax.set_ylim(1e-3, 1.0)
        ax.set_xticks(x)
        ax.set_xticklabels([rf"$2^{e}$" for e in nexps])
        ax.minorticks_on()
        ax.set_axisbelow(True)
        ax.grid(True, which="major", color="0.88", ls="-", alpha=1.0)
        ax.grid(True, which="minor", color="0.94", ls=":", alpha=1.0)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)

    ax_qmc.set_title(r"(a) Low-discrepancy", fontsize=8, pad=4)
    ax_prng.set_title("(b) LFSR-class, SBoNG, FSM, XSC", fontsize=8, pad=4)
    ax_qmc.set_ylabel(r"Mean $|\widehat{\mathrm{SCC}}|$")
    fig.supxlabel(
        r"Sequence length ($2^N$ bits), $N=3\ldots12$",
        fontsize=8.5,
        y=0.02,
    )
    lg0 = ax_qmc.legend(
        loc="upper right",
        fontsize=5.8,
        frameon=True,
        fancybox=False,
        edgecolor="0.72",
        facecolor="0.995",
        handlelength=1.6,
        borderpad=0.25,
    )
    lg0.get_frame().set_linewidth(0.45)
    lg1 = ax_prng.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.21),
        ncol=3,
        fontsize=5.6,
        columnspacing=0.6,
        handlelength=1.45,
        handletextpad=0.26,
        borderpad=0.22,
        labelspacing=0.18,
        frameon=True,
        fancybox=False,
        edgecolor="0.72",
        facecolor="0.995",
    )
    lg1.get_frame().set_linewidth(0.45)

    # Linear inset: large N, narrow y — separates methods that collapse on a log-scale main axis.
    ax_in = ax_prng.inset_axes((0.50, 0.07, 0.47, 0.40))
    zoom_lo = float(x[max(0, npts - 5)])
    zoom_hi = float(x[-1])
    ix = x >= zoom_lo - 0.5
    ax_in.set_xscale("log", base=2)
    ax_in.set_xticks(x[ix])
    ax_in.set_xticklabels([rf"$2^{e}$" for e, ok in zip(nexps, ix) if ok], fontsize=5.5)
    ax_in.set_yscale("linear")
    ax_in.set_ylim(0.0095, 0.034)
    ax_in.set_xlim(zoom_lo * 0.87, zoom_hi * 1.05)
    ax_in.grid(True, ls=":", color="0.82", alpha=1.0)
    for s in ("top", "right"):
        ax_in.spines[s].set_visible(False)
    ax_in.tick_params(labelsize=5.5)
    ax_in.set_title("Zoom: large $N$ (linear)", fontsize=6, pad=2)
    for key, _, ls, mk, lw in spec_prng:
        y = np.maximum(np.array(data["methods"][key], dtype=float), 1e-12)
        c = colors[key]
        z = 5 if key == "xsc_managed" else 3
        ax_in.plot(
            x,
            y,
            linestyle=ls,
            marker=mk,
            color=c,
            lw=lw * 0.9,
            ms=3.0 if mk != "*" else 3.8,
            markevery=1,
            mfc=c,
            mec=c,
            mew=0.25,
            zorder=z,
            label="_nolegend_",
        )

    fig.subplots_adjust(left=0.075, right=0.98, top=0.90, bottom=0.31)
    fig.savefig(pdf_path, format="pdf", dpi=300, bbox_inches="tight", pad_inches=0.03)
    fig.savefig(png_path, format="png", dpi=300, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trials", type=int, default=2500, help="Monte Carlo trials per N")
    ap.add_argument("--base-seed", type=int, default=42)
    ap.add_argument("--skip-run", action="store_true", help="Only plot from existing JSON")
    args = ap.parse_args()

    outd = _SCRIPT.parent / "out"
    outd.mkdir(exist_ok=True)
    json_path = outd / "eval_scc_methods.json"
    pdf_path = _SCRIPT.parent / "fig_scc_methods_convergence.pdf"
    png_path = _SCRIPT.parent / "fig_scc_methods_convergence.png"

    nexps = list(range(3, 13))
    thr = THRESHOLD_Q1_14_DEFAULT

    if args.skip_run:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    else:
        data = run_study(nexps, args.trials, args.base_seed, thr)
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print(f"Wrote {json_path}", flush=True)

    plot_figure(data, pdf_path, png_path)
    print(f"Wrote {pdf_path} and {png_path}", flush=True)


if __name__ == "__main__":
    main()
